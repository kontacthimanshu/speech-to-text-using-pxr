"""Phase 1 benchmark: repeated conversions with p50/p95 latency, RTF, peak RSS and sizes, plus the
10% latency/peak-memory regression rule against an accepted baseline (SC-074, research R-015)."""

from __future__ import annotations

import time
import tomllib
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict

from pare.config.loader import config_from_dict
from pare.config.schemas import ProjectConfig
from pare.evaluation.conversion_metrics import measure
from pare.pipeline import convert
from pare.provenance.env import environment_fingerprint

#: The Phase 1 benchmark workload, shared by `pare bench phase1` and the gate's SC-074 check so
#: that the accepted baseline and every later measurement time the same conversions.
DEFAULT_INPUTS = (
    "tone-1000hz-1s.wav",
    "sweep-100-7000hz-2s.wav",
    "two-tone-440-3000hz.wav",
    "silence-1s.wav",
    "sweep-stereo-44k1.wav",
)


#: Timed repeats per input in the baseline workload (after one warm-up).
DEFAULT_REPEAT = 20


def default_inputs(repo_root: Path) -> list[Path]:
    return [repo_root / "fixtures" / "signals" / name for name in DEFAULT_INPUTS]


REGRESSION_LIMIT = 1.10
WATCHED = ("latency_ms_p95", "peak_rss_bytes")


class Baseline(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    latency_ms_p95: float
    peak_rss_bytes: int
    env_fingerprint_id: str


class RegressionApproval(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    metric: str
    max_ratio: float
    reason: str
    approved_by: str


@dataclass
class Comparison:
    passed: bool | None
    max_ratio: float | None = None
    effective_ratio: float | None = None
    ratios: dict[str, float] = field(default_factory=dict)
    regressions: list[str] = field(default_factory=list)
    approved: list[str] = field(default_factory=list)
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compare_to_baseline(
    current: dict[str, Any],
    baseline: Baseline | None,
    *,
    approvals: list[RegressionApproval] | None = None,
) -> Comparison:
    """A >10% increase fails unless a signed approval covers that metric and ratio."""
    if baseline is None:
        return Comparison(
            None,
            reason="no accepted baseline (benchmarks/reference-machine.toml "
            "needs owner acceptance)",
        )
    ratios = {m: float(current[m]) / float(getattr(baseline, m)) for m in WATCHED}
    granted = {a.metric: a for a in approvals or [] if a.approved_by.strip()}
    regressions, approved = [], []
    for metric, ratio in ratios.items():
        if ratio > REGRESSION_LIMIT + 1e-12:
            approval = granted.get(metric)
            if approval is not None and ratio <= approval.max_ratio:
                approved.append(metric)
            else:
                regressions.append(metric)
    unapproved = [r for m, r in ratios.items() if m not in approved]
    effective = max(unapproved, default=1.0)
    return Comparison(
        not regressions,
        max(ratios.values()),
        round(effective, 6),
        {k: round(v, 6) for k, v in ratios.items()},
        regressions,
        approved,
    )


def load_baseline(path: Path) -> tuple[Baseline | None, list[RegressionApproval]]:
    """The accepted baseline, or ``None`` while the owner has not accepted one."""
    if not path.is_file():
        return None, []
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    approvals = [RegressionApproval.model_validate(a) for a in data.get("approved_regression", [])]
    accepted = data.get("accepted", {})
    figures = data.get("baseline", {})
    if not str(accepted.get("approved_by", "")).strip() or not figures:
        return None, approvals
    return Baseline.model_validate(figures), approvals


@dataclass
class BenchResult:
    inputs: list[str]
    repeat: int
    runs: int
    summary: dict[str, Any]
    per_input: list[dict[str, Any]]
    env_fingerprint_id: str
    warmup: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _pct(values: list[float], q: float) -> float:
    return round(float(np.percentile(np.asarray(values, dtype=np.float64), q)), 3)


def run_bench(
    inputs: list[Path],
    out_dir: Path,
    *,
    repeat: int = 5,
    warmup: int = 1,
    cfg: ProjectConfig | None = None,
) -> BenchResult:
    """Time ``repeat`` conversions per input after ``warmup`` untimed ones (imports, caches and
    first-touch allocation otherwise dominate the first run and make p95 meaningless)."""
    config = cfg or config_from_dict({}, Path.cwd())
    latencies: list[float] = []
    rtfs: list[float] = []
    peak = 0
    per_input = []
    sizes = {"wav_bytes": 0, "pxr_bytes": 0, "float32_npy_bytes": 0, "float32_bytes": 0}
    for wav in inputs:
        times = []
        record = None
        for w in range(warmup):
            convert(wav, out_dir / "conversions" / f"warmup-{w}", config, force=True)
        for i in range(repeat):
            start = time.perf_counter()
            record = convert(wav, out_dir / "conversions" / str(i), config, force=True)
            elapsed = time.perf_counter() - start
            times.append(elapsed * 1000.0)
            rtfs.append(elapsed / float(Decimal(record.original_duration_s or "1") or 1))
            peak = max(peak, record.peak_rss_bytes)
        if record is None:
            raise ValueError("repeat must be at least 1")
        latencies += times
        m = measure(record, wav)
        sizes["wav_bytes"] += m.wav_bytes
        sizes["pxr_bytes"] += m.pxr_bytes
        sizes["float32_npy_bytes"] += m.npy_bytes
        sizes["float32_bytes"] += m.float_bytes
        per_input.append(
            {
                "input": Path(wav).name,
                "latency_ms_p50": _pct(times, 50),
                "pxr_bytes": m.pxr_bytes,
                "pxr_sha256": record.pxr_sha256,
            }
        )
    summary = {
        "latency_ms_p50": _pct(latencies, 50),
        "latency_ms_p95": _pct(latencies, 95),
        "rtf_p50": round(float(np.percentile(rtfs, 50)), 6),
        "rtf_p95": round(float(np.percentile(rtfs, 95)), 6),
        "peak_rss_bytes": peak,
        "sizes": sizes,
    }
    env = environment_fingerprint(config.base_dir or Path.cwd())
    return BenchResult(
        [Path(p).name for p in inputs],
        repeat,
        len(latencies),
        summary,
        per_input,
        env.env_id,
        warmup,
    )


def render_bench_md(result: BenchResult, comparison: Comparison) -> str:
    s = result.summary
    lines = [
        "# PARE Phase 1 benchmark",
        "",
        f"Environment: `{result.env_fingerprint_id}`; inputs {len(result.inputs)}, "
        f"repeat {result.repeat}, runs {result.runs}.",
        "",
        "| Metric | Value |",
        "|--------|-------|",
        f"| Latency p50 (ms) | {s['latency_ms_p50']} |",
        f"| Latency p95 (ms) | {s['latency_ms_p95']} |",
        f"| RTF p50 | {s['rtf_p50']} |",
        f"| RTF p95 | {s['rtf_p95']} |",
        f"| Peak RSS (bytes) | {s['peak_rss_bytes']} |",
        *(f"| {k} | {v} |" for k, v in s["sizes"].items()),
        "",
        "## Regression check (10% rule)",
        "",
    ]
    if comparison.passed is None:
        lines.append(f"Not evaluated: {comparison.reason}.")
    else:
        lines.append(
            f"Ratios versus accepted baseline: {comparison.ratios}; "
            f"regressions: {comparison.regressions or 'none'}; "
            f"approved: {comparison.approved or 'none'}."
        )
    return "\n".join(lines) + "\n"


# --- Phase 2: WAV-to-result recognition latency (SC-206, SC-074 extension) ---------------------

#: Declared recognition workload: the in-vocabulary test-role WAVs of the fixture corpus, the first
#: ``RECOGNISE_INPUTS`` by sample id (resolved by :func:`recognise_inputs`).
RECOGNISE_INPUTS = 5
RECOGNISE_FIXTURES = ("fixtures", "recognition")


def recognise_inputs(repo_root: Path) -> list[Path]:
    from pare.corpus.registry import CorpusStore
    from pare.errors import ConfigError

    root = repo_root.joinpath(*RECOGNISE_FIXTURES)
    if not (root / "samples").is_dir() and not (root / "corpus" / "samples").is_dir():
        raise ConfigError(
            "E-ARGS",
            f"the declared recognition workload ({'/'.join(RECOGNISE_FIXTURES)}) is not under "
            f"{repo_root}; run from the repository root or pass --inputs",
        )
    store = CorpusStore(root)
    chosen = sorted(
        (s for s in store.samples() if s.split == "test" and s.target_kind == "word"),
        key=lambda s: s.sample_id,
    )[:RECOGNISE_INPUTS]
    return [store.audio_path(s.checksums["wav"]) for s in chosen]


def fixture_dictionary(repo_root: Path, out_dir: Path) -> Path:
    """Build the fixture dictionary (the default ``--dict`` of the benchmark)."""
    from pare.corpus.registry import CorpusStore
    from pare.dictionary.builder import build_dictionary
    from pare.tools.recognition_fixtures import FIXTURE_SPLIT
    from pare.vocabulary import load_vocabulary

    root = repo_root.joinpath(*RECOGNISE_FIXTURES)
    build = build_dictionary(
        FIXTURE_SPLIT,
        load_vocabulary(root / "vocabulary.toml"),
        CorpusStore(root),
        dictionary_id="bench-fixture",
        out_dir=out_dir,
    )
    return build.path


def run_bench_recognise(
    inputs: list[Path],
    dictionary: Path,
    *,
    repeat: int = DEFAULT_REPEAT,
    warmup: int = 1,
    cfg: ProjectConfig | None = None,
    rule: Path | None = None,
) -> dict[str, Any]:
    """WAV in, ranked result out, timed end to end (conversion, matching, decision).

    The dictionary is loaded once, as a resident recogniser would; ``warmup`` untimed recognitions
    per input precede ``repeat`` timed ones.
    """
    from pare.dictionary.format import load_dictionary
    from pare.matching.registry import get_matcher
    from pare.pipeline.convert import peak_rss_bytes
    from pare.recognition import recognise
    from pare.recognition.rejection import load_rule

    config = cfg or config_from_dict({}, Path.cwd())
    loaded = load_dictionary(dictionary, limits=config.recognition.limits)
    matcher = get_matcher(config.recognition.matcher)
    rejection = load_rule(rule) if rule is not None else None
    latencies: list[float] = []
    per_input = []
    for wav in inputs:
        for _ in range(warmup):
            recognise(wav, loaded, matcher=matcher, rule=rejection, cfg=config)
        times = []
        word = None
        for _ in range(repeat):
            start = time.perf_counter()
            result = recognise(wav, loaded, matcher=matcher, rule=rejection, cfg=config)
            times.append((time.perf_counter() - start) * 1000.0)
            word = result.candidates[0].word if result.candidates else None
        latencies += times
        per_input.append(
            {"input": Path(wav).name, "latency_ms_p50": _pct(times, 50), "top_word": word}
        )
    if not latencies:
        raise ValueError("repeat must be at least 1 and inputs non-empty")
    env = environment_fingerprint(config.base_dir or Path.cwd())
    return {
        "workload": {
            "inputs": [Path(p).name for p in inputs],
            "dictionary_id": loaded.header.dictionary_id,
            "dictionary_sha256": loaded.header.content_sha256,
            "n_templates": loaded.header.n_templates,
            "matcher_id": matcher.matcher_id,
            "repeat": repeat,
            "warmup": warmup,
        },
        "runs": len(latencies),
        "summary": {
            "latency_ms_p50": _pct(latencies, 50),
            "latency_ms_p95": _pct(latencies, 95),
            "peak_rss_bytes": peak_rss_bytes(),
        },
        "per_input": per_input,
        "env_fingerprint_id": env.env_id,
    }
