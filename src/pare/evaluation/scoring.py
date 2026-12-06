"""One trial through one representation (shared by ``reject fit`` and ``eval run``, R2-012).

``primary:pxr`` is always scored through :func:`pare.recognition.recognise` - for the noise
conditions the noisy audio is written as a WAV and converted by the Phase 1 pipeline, so the
primary result still comes from a decoded PXR. Baselines use the same endpointing, matcher,
word scoring and rule logic on their own (labelled) features and templates.
"""

from __future__ import annotations

import tempfile
import time
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pare.config.schemas import ProjectConfig
from pare.corpus.registry import CorpusStore
from pare.dictionary.format import LoadedDictionary, load_dictionary
from pare.errors import PareError
from pare.evaluation.representations import Condition, NoiseBank, RepresentationSource
from pare.evaluation.trials import Trial
from pare.guards.file_audit import data_files_opened, record_opens
from pare.matching.base import Matcher
from pare.matching.frontend import DEFAULT_FRONTEND, FrontendConfig
from pare.matching.registry import get_matcher
from pare.recognition.rejection import RejectionRule
from pare.recognition.service import decide, margin_of, recognise, score_query


@dataclass(frozen=True)
class TrialOutcome:
    """A trial's result in compact form (data-model §7 ``TrialResult``)."""

    trial: Trial
    condition: str
    status: str  # ok | no_speech | duration
    outcome: str
    reason: str | None
    candidates: tuple[tuple[str, float, str], ...]  # (word, distance_norm, best template)
    margin: float | None
    latency_ms: float
    #: Data files the primary recognition opened (SC-208 trace); empty for baselines.
    opened: tuple[str, ...] = ()
    #: Exception type for ``outcome == "error"`` (a crash, SC-204) or the refusal code.
    error: str | None = None
    #: SC-205: the full primary result carried candidates, versions and rejection fields.
    complete: bool | None = None

    @property
    def top_word(self) -> str | None:
        return self.candidates[0][0] if self.candidates else None

    @property
    def d1(self) -> float | None:
        return self.candidates[0][1] if self.candidates else None

    def to_dict(self) -> dict[str, Any]:
        return {
            **self.trial.model_dump(mode="json"),
            "condition": self.condition,
            "status": self.status,
            "outcome": self.outcome,
            "reason": self.reason,
            "top3": [
                {"word": w, "distance_norm": d, "best_template_id": t}
                for w, d, t in self.candidates[:3]
            ],
            "margin": self.margin,
            "latency_ms": round(self.latency_ms, 3),
            "files_opened": list(self.opened),
            "error": self.error,
            "complete": self.complete,
        }


EARLY_REASONS = ("no_speech", "duration_out_of_range")


def result_complete(result: Any, *, rule_given: bool) -> bool:
    """SC-205: ranked candidates (unless rejected before matching), every version field, and
    rejection behaviour (a reason whenever the outcome is not ``recognised`` under a rule)."""
    v = result.versions
    versions_ok = all(
        (
            v.pare,
            v.dictionary_id,
            v.dictionary_format_version,
            v.matcher_id,
            v.frontend_id,
            v.feature_config_id,
        )
    ) and (v.rejection_rule_id is not None or not rule_given)
    early = result.reason in EARLY_REASONS
    candidates_ok = early or bool(result.candidates)
    ranks_ok = [c.rank for c in result.candidates] == list(range(1, len(result.candidates) + 1))
    if result.outcome == "recognised":
        rejection_ok = result.reason is None and result.word is not None
    elif result.outcome == "rejected":
        rejection_ok = result.reason is not None
    else:  # uncertain: a reason under a rule, or the declared absence of a rule
        rejection_ok = result.reason is not None or (
            not rule_given and "no_rejection_rule" in result.quality_flags
        )
    return bool(versions_ok and candidates_ok and ranks_ok and rejection_ok)


def _status(reason: str | None) -> str:
    return {"no_speech": "no_speech", "duration_out_of_range": "duration"}.get(reason or "", "ok")


class TrialScorer:
    def __init__(
        self,
        representation: str,
        store: CorpusStore,
        dictionary: LoadedDictionary,
        *,
        matcher: Matcher,
        cfg: ProjectConfig,
        frontend: FrontendConfig = DEFAULT_FRONTEND,
        noise: NoiseBank | None = None,
    ) -> None:
        self.source = RepresentationSource(representation, store, frontend=frontend, noise=noise)
        self.representation = self.source.representation
        self.store = store
        self.dictionary = dictionary
        self.matcher = matcher
        self.cfg = cfg
        self.frontend = frontend
        self._prepared = self.source.dictionary(dictionary)

    def check_rule(self, rule: RejectionRule) -> None:
        rule.check(
            matcher_id=self.matcher.matcher_id,
            dictionary_sha256=self.dictionary.header.content_sha256,
            frontend_id=self.frontend.frontend_id,
            representation=self.representation,
        )

    def score(
        self, trial: Trial, condition: Condition = "clean", rule: RejectionRule | None = None
    ) -> TrialOutcome:
        """One trial. A refusal becomes outcome ``refused`` and any other exception outcome
        ``error`` (a crash, counted by SC-204) - neither aborts the run. A rule that does not
        match the representation is a configuration error and is raised."""
        sample = self.store.get_sample(trial.sample_id)
        if rule is not None and self.representation != "primary:pxr":
            self.check_rule(rule)
        start = time.perf_counter()
        opened: tuple[str, ...] = ()
        complete: bool | None = None
        try:
            if self.representation == "primary:pxr":
                with record_opens() as paths:
                    result = self._primary(sample, condition, rule)
                opened = tuple(data_files_opened(paths))
                complete = result_complete(result, rule_given=rule is not None)
                cands = tuple(
                    (c.word, c.distance_norm, c.best_template_id) for c in result.candidates
                )
                outcome, reason, margin = result.outcome, result.reason, result.margin
            else:
                utt = self.source.utterance(sample, condition)
                scored = score_query(
                    utt,
                    self._prepared,
                    self.matcher,
                    max_cells=self.cfg.recognition.limits.max_dtw_cells,
                )
                outcome, reason, _ = decide(scored, rule)
                early = reason in ("no_speech", "duration_out_of_range")
                words = [] if early else scored.words[:3]
                cands = tuple((w.word_id, w.distance_norm, w.best_template_id) for w in words)
                margin = None if early else margin_of(scored.words)
        except PareError as exc:
            if exc.code == "E-REJECT-MISMATCH":
                raise
            latency = (time.perf_counter() - start) * 1000.0
            return TrialOutcome(
                trial, condition, "refused", "refused", None, (), None, latency, error=exc.code
            )
        except Exception as exc:
            latency = (time.perf_counter() - start) * 1000.0
            return TrialOutcome(
                trial,
                condition,
                "error",
                "error",
                None,
                (),
                None,
                latency,
                error=type(exc).__name__,
            )
        latency = (time.perf_counter() - start) * 1000.0
        return TrialOutcome(
            trial,
            condition,
            _status(reason),
            outcome,
            reason,
            cands,
            margin,
            latency,
            opened,
            complete=complete,
        )

    def _primary(self, sample: Any, condition: Condition, rule: RejectionRule | None) -> Any:
        kwargs: dict[str, Any] = {
            "matcher": self.matcher,
            "rule": rule,
            "cfg": self.cfg,
            "frontend": self.frontend,
        }
        pxr = self.source.pxr
        if condition == "clean":
            if not pxr.has(sample):
                from pare.errors import CorpusRefused

                raise CorpusRefused(
                    "E-CORPUS-STATE",
                    "sample has no converted PXR; run `pare corpus to-pxr` first",
                    field="sample_id",
                    found=sample.sample_id,
                )
            return recognise(
                pxr.pxr_path(sample), self.dictionary, sidecar=pxr.sidecar_path(sample), **kwargs
            )
        with tempfile.TemporaryDirectory(prefix="pare-eval-") as tmp:
            wav = Path(tmp) / f"{sample.sample_id}.{condition}.wav"
            wav.write_bytes(self.source.noisy_wav_bytes(sample, condition))
            return recognise(wav, self.dictionary, **kwargs)


# --- parallel scoring (process pool; deterministic order) ----------------------------------------

_WORKER: TrialScorer | None = None


def _init_worker(
    representation: str,
    data_root: str,
    dictionary_path: str,
    matcher_id: str,
    matcher_params: dict[str, Any],
    cfg_json: str,
    need_bg: bool,
) -> None:
    global _WORKER
    store = CorpusStore(data_root)
    cfg = ProjectConfig.model_validate_json(cfg_json)
    _WORKER = TrialScorer(
        representation,
        store,
        load_dictionary(dictionary_path, limits=cfg.recognition.limits),
        matcher=get_matcher(matcher_id, **matcher_params),
        cfg=cfg,
        noise=NoiseBank.from_store(store) if need_bg else None,
    )


def _work(args: tuple[Trial, str, str | None]) -> TrialOutcome:
    if _WORKER is None:
        raise RuntimeError("scoring worker not initialised")
    trial, condition, rule_json = args
    rule = None if rule_json is None else RejectionRule.model_validate_json(rule_json)
    return _WORKER.score(trial, condition, rule)  # type: ignore[arg-type]


def score_many(
    items: Sequence[tuple[Trial, Condition]],
    *,
    representation: str,
    store: CorpusStore,
    dictionary: LoadedDictionary,
    matcher: Matcher,
    cfg: ProjectConfig,
    rule: RejectionRule | None = None,
    jobs: int = 1,
) -> Iterator[TrialOutcome]:
    """Score ``(trial, condition)`` pairs in input order; ``jobs > 1`` uses worker processes."""
    need_bg = any(c == "bg10db" for _, c in items)
    if jobs <= 1:
        scorer = TrialScorer(
            representation,
            store,
            dictionary,
            matcher=matcher,
            cfg=cfg,
            noise=NoiseBank.from_store(store) if need_bg else None,
        )
        for trial, condition in items:
            yield scorer.score(trial, condition, rule)
        return
    rule_json = None if rule is None else rule.model_dump_json()
    init = (
        representation,
        str(store.data_root),
        str(dictionary.path),
        matcher.matcher_id,
        dict(matcher.params),
        cfg.model_dump_json(),
        need_bg,
    )
    with ProcessPoolExecutor(max_workers=jobs, initializer=_init_worker, initargs=init) as pool:
        yield from pool.map(_work, [(t, c, rule_json) for t, c in items], chunksize=8)
