"""Phase 2 gate inputs (contracts/gate-phase2.md): the pinned corpus, two dictionary builds, the
rejection rules fitted on validation and the test evaluations of every representation.

The corpus is declared by a pin TOML (``benchmarks/phase2-corpus.toml``, or a fixture pin in
tests) named by the gate definition's ``inputs.corpus_pin``:

```toml
schema_version = 1
label = "formal"                      # "fixture" pins are reported as such
bundle = "corpus-bundles/phase2-v3"   # restored and verified (bundle.json hash) ...
bundle_sha256 = "sha256:..."
# data_root = "fixtures/recognition"  # ... or a corpus store copied as is (fixtures)
split_id = "phase2-v3"
split_frozen_sha256 = "sha256:..."
vocabulary = "phase2-v1"              # built-in id or repo-relative TOML
dictionary_id = "phase2-v1"
matcher = "pare-dtw-slope2-v1"
fitted_at = "2026-12-06"              # fixed, so the rule content hash is reproducible
conditions = ["clean", "white10db", "bg10db"]   # primary:pxr
baseline_conditions = ["clean"]                 # the other three representations
jobs = 0                              # worker processes; 0 = all logical cores
```

Everything is computed once per gate run in ``<out>/work/phase2`` and shared by the collectors.
A missing or mismatching corpus makes every Phase 2 collector BLOCKED with the reason.
"""

from __future__ import annotations

import os
import shutil
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pare.config.schemas import ProjectConfig
from pare.corpus.registry import CorpusStore
from pare.dictionary.format import LoadedDictionary
from pare.evaluation.recognition_eval import EvalRun
from pare.evaluation.representations import REPRESENTATIONS
from pare.evaluation.scoring import TrialOutcome
from pare.provenance.hashing import sha256_bytes, sha256_file
from pare.recognition.rejection import RejectionRule, TrialScores
from pare.vocabulary.model import Vocabulary

CACHE_KEY = "phase2"


@dataclass(frozen=True)
class CorpusPin:
    label: str
    split_id: str
    split_frozen_sha256: str
    vocabulary: str
    dictionary_id: str
    matcher: str
    fitted_at: str
    bundle: Path | None = None
    bundle_sha256: str | None = None
    data_root: Path | None = None
    conditions: tuple[str, ...] = ("clean", "white10db", "bg10db")
    baseline_conditions: tuple[str, ...] = ("clean",)
    jobs: int = 0
    source: str = ""

    @property
    def workers(self) -> int:
        return self.jobs if self.jobs > 0 else max(1, os.cpu_count() or 1)


def load_pin(path: Path, repo_root: Path) -> CorpusPin:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    vocab = str(raw["vocabulary"])
    if vocab.endswith(".toml"):
        vocab = str(repo_root / vocab)
    return CorpusPin(
        label=str(raw.get("label", "formal")),
        split_id=str(raw["split_id"]),
        split_frozen_sha256=str(raw["split_frozen_sha256"]),
        vocabulary=vocab,
        dictionary_id=str(raw["dictionary_id"]),
        matcher=str(raw["matcher"]),
        fitted_at=str(raw["fitted_at"]),
        bundle=repo_root / raw["bundle"] if raw.get("bundle") else None,
        bundle_sha256=raw.get("bundle_sha256"),
        data_root=repo_root / raw["data_root"] if raw.get("data_root") else None,
        conditions=tuple(raw.get("conditions", ("clean", "white10db", "bg10db"))),
        baseline_conditions=tuple(raw.get("baseline_conditions", ("clean",))),
        jobs=int(raw.get("jobs", 0)),
        source=path.as_posix(),
    )


@dataclass
class Phase2Results:
    """What the Phase 2 collectors read. ``status == "blocked"`` carries the reason."""

    status: str
    reason: str | None = None
    pin: CorpusPin | None = None
    store: CorpusStore | None = None
    vocabulary: Vocabulary | None = None
    cfg: ProjectConfig | None = None
    dictionary: LoadedDictionary | None = None
    dictionary_builds: list[dict[str, Any]] = field(default_factory=list)
    rules: dict[str, RejectionRule] = field(default_factory=dict)
    fit_scores: dict[str, list[TrialScores]] = field(default_factory=dict)
    unseen_validation: list[TrialOutcome] = field(default_factory=list)
    runs: dict[str, EvalRun] = field(default_factory=dict)
    timings_s: dict[str, float] = field(default_factory=dict)
    work_dir: Path | None = None

    @property
    def primary(self) -> EvalRun | None:
        return self.runs.get("primary:pxr")

    def outcomes(self, representation: str = "primary:pxr") -> list[TrialOutcome]:
        run = self.runs.get(representation)
        return list(run.outcomes) if run is not None else []


def _dir_digest(path: Path) -> str:
    """Digest of a dictionary directory: every file's name and SHA-256, sorted."""
    parts = [f"{p.name}:{sha256_file(p)}" for p in sorted(path.iterdir()) if p.is_file()]
    return sha256_bytes("\n".join(parts).encode("utf-8"))


def _restore(pin: CorpusPin, target: Path) -> str | None:
    """Fill ``target`` with the pinned corpus; returns a BLOCKED reason or ``None``."""
    from pare.corpus.exporter import import_bundle
    from pare.errors import PareError

    if target.exists():
        shutil.rmtree(target)
    if pin.data_root is not None:
        if not pin.data_root.is_dir():
            return f"corpus data root {pin.data_root.name} missing"
        shutil.copytree(pin.data_root, target)
        return None
    if pin.bundle is None or not (pin.bundle / "bundle.json").is_file():
        return "corpus bundle missing (restore corpus-bundles/; see benchmarks/phase2-corpus.toml)"
    digest = sha256_file(pin.bundle / "bundle.json")
    if digest != pin.bundle_sha256:
        return f"corpus bundle digest mismatch: {digest} != pinned {pin.bundle_sha256}"
    target.mkdir(parents=True)
    try:
        import_bundle(pin.bundle, CorpusStore(target))
    except PareError as exc:
        return f"corpus bundle refused: {exc.code} {exc.message}"
    return None


def prepare(
    pin: CorpusPin, work: Path, cfg: ProjectConfig, *, env_id: str | None = None
) -> Phase2Results:
    """Restore, convert, build (twice), fit per representation, evaluate the test role."""
    from pare.corpus.pxr_store import convert_split
    from pare.dictionary.builder import build_dictionary
    from pare.dictionary.format import load_dictionary
    from pare.evaluation.recognition_eval import run_evaluation
    from pare.evaluation.scoring import score_many
    from pare.evaluation.trials import build_trials, frozen_split
    from pare.matching.registry import get_matcher
    from pare.recognition.fitting import fit_on_split
    from pare.recognition.rejection import freeze_rule, save_rule
    from pare.vocabulary import load_vocabulary

    timings: dict[str, float] = {}
    clock = time.perf_counter()

    def lap(name: str) -> None:
        nonlocal clock
        now = time.perf_counter()
        timings[name] = round(now - clock, 3)
        clock = now

    data = work / "data"
    reason = _restore(pin, data)
    if reason is not None:
        return Phase2Results("blocked", reason, pin)
    store = CorpusStore(data)
    if not store.split_exists(pin.split_id):
        return Phase2Results("blocked", f"split {pin.split_id} not in the corpus", pin)
    frozen = frozen_split(pin.split_id, store)
    if frozen.frozen_sha256 != pin.split_frozen_sha256:
        return Phase2Results(
            "blocked",
            f"frozen split hash {frozen.frozen_sha256} != pinned {pin.split_frozen_sha256}",
            pin,
        )
    lap("restore")
    convert_split(store, cfg, pin.split_id, jobs=pin.workers)
    lap("to_pxr")
    vocabulary = load_vocabulary(pin.vocabulary)
    builds = []
    for i in (1, 2):
        build = build_dictionary(
            pin.split_id,
            vocabulary,
            store,
            dictionary_id=pin.dictionary_id,
            out_dir=work / f"dict-build-{i}",
            limits=cfg.recognition.limits,
        )
        builds.append(
            {
                "build": i,
                "path": build.path.as_posix(),
                "content_sha256": build.header.content_sha256,
                "files_sha256": _dir_digest(build.path),
            }
        )
    lap("dictionary_builds")
    dictionary = load_dictionary(str(builds[0]["path"]), limits=cfg.recognition.limits)
    matcher = get_matcher(pin.matcher)
    results = Phase2Results(
        "ok", None, pin, store, vocabulary, cfg, dictionary, builds, work_dir=work
    )
    for rep in REPRESENTATIONS:
        rule, scores = fit_on_split(
            pin.split_id,
            store,
            vocabulary,
            dictionary,
            matcher=matcher,
            cfg=cfg,
            fitted_at=pin.fitted_at,
            representation=rep,
            jobs=pin.workers,
        )
        path = work / "rules" / f"{pin.split_id}.{matcher.matcher_id}.{rep.replace(':', '-')}.json"
        results.rules[rep] = freeze_rule(save_rule(rule, path))
        results.fit_scores[rep] = scores
        lap(f"fit:{rep}")
    unseen = [
        t
        for t in build_trials(pin.split_id, "validation", store, vocabulary)
        if t.source == "synthetic_unseen"
    ]
    results.unseen_validation = list(
        score_many(
            [(t, "clean") for t in unseen],
            representation="primary:pxr",
            store=store,
            dictionary=dictionary,
            matcher=matcher,
            cfg=cfg,
            rule=results.rules["primary:pxr"],
            jobs=pin.workers,
        )
    )
    lap("unseen_validation")
    for rep in REPRESENTATIONS:
        conditions = pin.conditions if rep == "primary:pxr" else pin.baseline_conditions
        results.runs[rep] = run_evaluation(
            pin.split_id,
            store,
            vocabulary,
            dictionary,
            matcher=matcher,
            cfg=cfg,
            rule=results.rules[rep],
            out_dir=work / "eval",
            role="test",
            representation=rep,
            conditions=conditions,  # type: ignore[arg-type]
            jobs=pin.workers,
            env_id=env_id,
        )
        lap(f"eval:{rep}")
    results.timings_s = timings
    return results


def results_for(ctx: Any) -> Phase2Results:
    """The shared, lazily computed Phase 2 results of a gate run (``ctx``: CollectContext)."""
    cached = ctx.cache.get(CACHE_KEY)
    if cached is not None:
        return cached  # type: ignore[no-any-return]
    rel = ctx.inputs.get("corpus_pin")
    if not rel:
        result = Phase2Results("blocked", "the gate definition declares no inputs.corpus_pin")
    else:
        path = ctx.repo_root / rel
        if not path.is_file():
            result = Phase2Results("blocked", f"corpus pin {rel} missing")
        else:
            pin = load_pin(path, ctx.repo_root)
            result = prepare(pin, ctx.work_dir / "phase2", ctx.cfg)
    ctx.cache[CACHE_KEY] = result
    return result
