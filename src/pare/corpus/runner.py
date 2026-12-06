"""Generation runner (data-model §10): budget, rate limit, retries, cancellation, resume.

Item state machine: ``planned -> requested -> (synthesized | failed_transient | failed_permanent |
budget_exhausted | cancelled)``; ``synthesized -> validating -> (accepted | quarantined)``;
``failed_transient -> requested`` with exponential backoff (1 s, 2 s, 4 s ...) plus jitter from a
seeded RNG, at most ``max_attempts`` attempts. Run state is persisted after every transition so an
interrupted run resumes: accepted items whose audio still verifies are skipped, everything else
is re-planned and partial files are deleted.
"""

from __future__ import annotations

import math
import random
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol

from pare.config.limits import Limits
from pare.corpus.augment import augment_sample, derive_seed
from pare.corpus.manifest import Budget as BudgetSpec
from pare.corpus.manifest import ExecutionSpec
from pare.corpus.planner import GenerationPlan, PlanItem
from pare.corpus.providers.base import (
    PermanentProviderError,
    QuotaExceeded,
    SynthesisProvider,
    SynthesisResult,
    TransientProviderError,
)
from pare.corpus.providers.cached import store_in_cache
from pare.corpus.quality import assess_wav
from pare.corpus.records import AugmentationLineage, CorpusSample
from pare.corpus.registry import CorpusStore
from pare.corpus.rights import load_rights_dir
from pare.corpus.textnorm import normalize_text
from pare.errors import AudioRefused, ConfigError
from pare.pipeline.cancel import CancelToken
from pare.pipeline.convert import new_id
from pare.provenance.store import write_bytes_atomic

FINAL_STATES = {"accepted", "quarantined", "failed_permanent"}
STOP_EXIT = {"budget_exhausted": 6, "quota_exhausted": 6, "cancelled": 6}


class Clock(Protocol):
    def now(self) -> float: ...

    def sleep(self, seconds: float) -> None: ...


class SystemClock:
    def now(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds)


@dataclass(frozen=True)
class Budget:
    """Hard ceilings across resumes: requests, cost units and wall-clock seconds."""

    max_requests: int
    max_cost_units: float = 0.0
    max_wall_s: float = math.inf

    @classmethod
    def from_spec(cls, spec: BudgetSpec) -> Budget:
        return cls(spec.max_requests, spec.max_cost_units, spec.max_wall_s)


@dataclass(frozen=True)
class Execution:
    concurrency: int = 1
    timeout_s: float = 30.0
    max_attempts: int = 3
    max_requests_per_s: float = 5.0
    seed: int = 0

    @classmethod
    def from_spec(cls, spec: ExecutionSpec) -> Execution:
        return cls(
            spec.concurrency, spec.timeout_s, spec.max_attempts, spec.max_requests_per_s, spec.seed
        )

    def backoff_s(self, attempt: int, key: str) -> float:
        """``2**(attempt-1)`` seconds plus up to 25% jitter from an RNG seeded per item/attempt."""
        base = 2.0 ** (attempt - 1)
        rng = random.Random(f"{self.seed}:{key}:{attempt}")  # noqa: S311  # nosec B311
        return base + rng.uniform(0, 0.25 * base)


@dataclass
class RunItem:
    item_key: str
    request_sha256: str
    target_id: str
    voice_id: str
    state: str = "planned"
    attempts: int = 0
    last_error: str | None = None
    sample_id: str | None = None


@dataclass
class GenerationRun:
    run_id: str
    manifest_id: str
    manifest_sha256: str
    provider: str
    status: str = "running"
    items: list[RunItem] = field(default_factory=list)
    budget_used: int = 0
    cost_used: float = 0.0
    cache_root: str | None = None

    @property
    def exit_code(self) -> int:
        if self.status in STOP_EXIT:
            return STOP_EXIT[self.status]
        return 0 if self.status == "completed" else 2

    @property
    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for item in self.items:
            out[item.state] = out.get(item.state, 0) + 1
        return out

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GenerationRun:
        items = [RunItem(**i) for i in data["items"]]
        return cls(**{**data, "items": items})


class _Pacer:
    """Token bucket of capacity one: requests start at least ``1/rate`` seconds apart, so no
    1-second window ever holds more than ``rate`` requests."""

    def __init__(self, clock: Clock, rate: float) -> None:
        self._clock = clock
        self._interval = 1.0 / rate
        self._next: float | None = None
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = self._clock.now()
            slot = now if self._next is None else max(now, self._next)
            self._next = slot + self._interval
        if slot > now:
            self._clock.sleep(slot - now)


class _Runner:
    def __init__(
        self,
        plan: GenerationPlan,
        provider: SynthesisProvider,
        store: CorpusStore,
        run: GenerationRun,
        budget: Budget,
        execution: Execution,
        clock: Clock,
        cancel: CancelToken | None,
        cache_root: Path | None,
        limits: Limits,
        augment: bool,
    ) -> None:
        self.plan, self.provider, self.store, self.run = plan, provider, store, run
        self.budget, self.ex, self.clock, self.cancel = budget, execution, clock, cancel
        self.cache_root, self.limits, self.augment = cache_root, limits, augment
        self.by_key: dict[str, PlanItem] = {i.item_key: i for i in plan.items}
        self.lock = threading.RLock()
        self.pacer = _Pacer(clock, execution.max_requests_per_s)
        self.stop_status: str | None = None
        self.started = clock.now()
        self.cost_per_request = provider.capabilities().cost_per_request

    def persist(self) -> None:
        with self.lock:
            self.store.put_run(self.run)

    def _admit(self, item: RunItem) -> bool:
        """Budget/cancel checks and request accounting, atomically."""
        with self.lock:
            if self.stop_status is not None:
                return False
            if self.cancel is not None and self.cancel.cancelled:
                self.stop_status = "cancelled"
                return False
            over_cost = (
                self.cost_per_request > 0
                and self.run.cost_used + self.cost_per_request > self.budget.max_cost_units
            )
            over_wall = self.clock.now() - self.started > self.budget.max_wall_s
            if self.run.budget_used >= self.budget.max_requests or over_cost or over_wall:
                item.state = "budget_exhausted"
                self.stop_status = "budget_exhausted"
                self.persist()
                return False
            self.run.budget_used += 1
            self.run.cost_used += self.cost_per_request
            item.state = "requested"
            item.attempts += 1
            self.persist()
            return True

    def process(self, item: RunItem) -> None:
        planned = self.by_key[item.item_key]
        while self._admit(item):
            self.pacer.wait()
            try:
                result = self.provider.synthesize(planned.request, timeout_s=self.ex.timeout_s)
            except TransientProviderError as exc:
                with self.lock:
                    item.state, item.last_error = "failed_transient", exc.code
                    self.persist()
                if item.attempts >= self.ex.max_attempts:
                    return
                self.clock.sleep(self.ex.backoff_s(item.attempts, item.item_key))
                continue
            except QuotaExceeded as exc:
                with self.lock:
                    item.state, item.last_error = "budget_exhausted", exc.code
                    self.stop_status = "quota_exhausted"
                    self.persist()
                return
            except PermanentProviderError as exc:
                with self.lock:
                    item.state, item.last_error = "failed_permanent", exc.code
                    self.persist()
                return
            self._register(item, planned, result)
            return

    def _register(self, item: RunItem, planned: PlanItem, result: SynthesisResult) -> None:
        partial = self.store.partial_path(item.item_key)
        write_bytes_atomic(partial, result.wav_bytes, force=True)
        with self.lock:
            item.state = "synthesized"
            self.persist()
        if self.cache_root is not None and self.provider.provider_id != "cached":
            store_in_cache(self.cache_root, planned.request, result)
        item.state = "validating"
        kind = self.plan.manifest.target(planned.target_id).kind
        quality = assess_wav(result.wav_bytes, self.limits, expect_silence=kind == "non_speech")
        sample = self._sample(planned, result, quality.disposition)
        stored = self._store_sample(sample, result.wav_bytes)
        partial.unlink(missing_ok=True)
        with self.lock:
            item.state = "accepted" if stored.accepted else "quarantined"
            item.sample_id = stored.sample_id
            self.persist()
        if stored.accepted and self.augment:
            for spec in self.plan.manifest.augmentations:
                for params in spec.settings():
                    augment_sample(
                        stored,
                        self.store,
                        spec.kind,
                        params,
                        seed=derive_seed(spec.seed, stored.sample_id),
                        limits=self.limits,
                    )

    def _store_sample(self, sample: CorpusSample, wav: bytes) -> CorpusSample:
        try:
            return self.store.register_audio(sample, wav)
        except AudioRefused:
            sha = self.store.put_audio(wav)
            refused = sample.model_copy(update={"checksums": {"wav": sha}})
            self.store.put_sample(refused)
            return refused

    def _sample(self, planned: PlanItem, result: SynthesisResult, disposition: str) -> CorpusSample:
        manifest = self.plan.manifest
        target = manifest.target(planned.target_id)
        voice = self.plan.voices[planned.voice_id]
        hex_ = planned.item_key.removeprefix("sha256:")[:26]
        variants: list[list[str]] = []
        if manifest.lexicon and target.kind == "word":
            from pare.corpus.phonetics import load_lexicon

            variants = [
                list(p.phones)
                for p in load_lexicon(manifest.lexicon).pronunciations(target.normalized_text)
            ]
        if not variants and target.expected_phones:
            variants = [list(target.expected_phones)]
        unsupported = sorted(set(planned.unsupported) | set(result.unsupported))
        return CorpusSample.model_construct(
            schema_version=1,
            sample_id=f"smp_{hex_}",
            recording_id=None,
            intended_text=planned.request.text,
            normalized_text=normalize_text(planned.request.text),
            expected_phones=list(target.expected_phones) if target.expected_phones else None,
            pronunciation_variants=variants,
            voice_id=voice.voice_id,
            identity_group=voice.identity_group,
            provider=result.provider_id,
            provider_model=result.provider_model,
            provider_version=result.engine_version,
            synthesis_settings={
                "request": planned.request.to_dict(),
                "engine_args": list(result.engine_args),
                "unsupported": unsupported,
                "carrier": planned.carrier,
                "realization_index": planned.realization_index,
                "manifest_id": manifest.manifest_id,
                "item_key": planned.item_key,
                **(
                    {
                        "grid_role": planned.grid_role,
                        "grid_spare": planned.spare,
                        "grid_required": planned.required,
                    }
                    if planned.grid_role is not None
                    else {}
                ),
                **({"fixed_role": planned.fixed_role} if planned.fixed_role else {}),
            },
            seed=planned.request.seed,
            source_type="synthetic",
            language=voice.language,
            accent=voice.accent,
            augmentation_lineage=AugmentationLineage(
                parent_sample_id=None, family_id=f"fam_{hex_}", ops=[]
            ),
            audio_params={},
            checksums={},
            rights_ref=voice.rights_ref,
            split="unassigned",
            duplicate_family_id=None,
            quality_disposition=disposition,
            timings=[],
            target_id=target.target_id,
            target_kind=target.kind,
            context_type=target.context_type,
        )


def load_run(store: CorpusStore, run_id: str) -> GenerationRun:
    return GenerationRun.from_dict(store.get_run_record(run_id))


def load_runs(store: CorpusStore) -> list[GenerationRun]:
    return [load_run(store, run_id) for run_id in store.run_ids()]


def _resume(store: CorpusStore, run_id: str, plan: GenerationPlan) -> GenerationRun:
    run = load_run(store, run_id)
    if run.manifest_sha256 != plan.manifest_sha256:
        raise ConfigError(
            "E-CORPUS-STATE",
            "resume with a different manifest",
            field="--resume",
            found=plan.manifest_sha256,
            required=run.manifest_sha256,
        )
    store.clear_partials()
    known = {i.item_key for i in run.items}
    run.items.extend(
        RunItem(i.item_key, i.request_sha256, i.target_id, i.voice_id)
        for i in plan.items
        if i.item_key not in known
    )
    for item in run.items:
        verified = (
            item.state == "accepted"
            and item.sample_id is not None
            and store.has_sample(item.sample_id)
            and store.audio_verifies(store.get_sample(item.sample_id).checksums["wav"])
        )
        if verified or item.state in ("quarantined", "failed_permanent"):
            continue
        item.state, item.attempts, item.last_error = "planned", 0, None
    run.status = "running"
    return run


def generate(
    plan: GenerationPlan,
    provider: SynthesisProvider,
    store: CorpusStore,
    *,
    budget: Budget,
    concurrency: int | None = None,
    cancel: CancelToken | None = None,
    resume_run_id: str | None = None,
    execution: Execution | None = None,
    clock: Clock | None = None,
    cache_root: Path | str | None = None,
    limits: Limits | None = None,
    augment: bool = True,
    on_item: Callable[[RunItem], None] | None = None,
) -> GenerationRun:
    """Run (or resume) generation of ``plan`` through ``provider`` into ``store``."""
    ex = execution or Execution.from_spec(plan.manifest.execution)
    if concurrency is not None:
        ex = Execution(concurrency, ex.timeout_s, ex.max_attempts, ex.max_requests_per_s, ex.seed)
    if not 1 <= ex.concurrency <= 8:
        raise ConfigError(
            "E-ARGS",
            "concurrency outside 1..8",
            field="concurrency",
            found=ex.concurrency,
            required="1..8",
        )
    if resume_run_id is not None:
        run = _resume(store, resume_run_id, plan)
        run.provider = provider.provider_id
    else:
        run = GenerationRun(
            new_id("run"),
            plan.manifest.manifest_id,
            plan.manifest_sha256,
            provider.provider_id,
            items=[
                RunItem(i.item_key, i.request_sha256, i.target_id, i.voice_id) for i in plan.items
            ],
            cache_root=str(cache_root) if cache_root is not None else None,
        )
    rights = load_rights_dir()
    for voice_id in {i.voice_id for i in plan.items}:
        voice = plan.voices[voice_id]
        store.put_voice(voice)
        if voice.rights_ref in rights:
            store.put_rights(rights[voice.rights_ref])
    store.put_manifest(plan.manifest)
    runner = _Runner(
        plan,
        provider,
        store,
        run,
        budget,
        ex,
        clock or SystemClock(),
        cancel,
        Path(cache_root) if cache_root is not None else None,
        limits or Limits(),
        augment,
    )
    pending = [i for i in run.items if i.state == "planned" and i.item_key in runner.by_key]

    def work(item: RunItem) -> None:
        runner.process(item)
        if on_item is not None:
            on_item(item)

    if ex.concurrency == 1:
        for item in pending:
            if runner.stop_status is not None:
                break
            work(item)
    else:
        with ThreadPoolExecutor(max_workers=ex.concurrency) as pool:
            list(pool.map(work, pending))
    with runner.lock:
        if runner.stop_status is not None:
            run.status = runner.stop_status
        elif all(i.state in ("accepted", "quarantined") for i in run.items):
            run.status = "completed"
        else:
            run.status = "completed_with_failures"
        runner.persist()
    return run
