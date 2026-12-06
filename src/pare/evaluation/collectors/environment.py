"""SC-074: pinned environment, p50/p95 latency, RTF, peak RAM and storage, and the 10% regression
rule against the accepted baseline in benchmarks/reference-machine.toml."""

from __future__ import annotations

import json
import subprocess  # nosec B404
import sys
from pathlib import Path
from typing import Any

from pare.bench.runner import DEFAULT_REPEAT, Comparison, compare_to_baseline, load_baseline
from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked
from pare.evaluation.collectors.resources import summarize
from pare.provenance.env import environment_fingerprint

NAME = "environment"
#: Timed repeats per benchmark input (after one warm-up). The regression check runs exactly
#: `pare bench phase1` (same inputs, repeats and warm-up) so it is comparable with the accepted
#: baseline, and in a fresh process so that peak RSS measures the conversions, not whatever the
#: gate process allocated earlier.
BENCH_REPEAT = DEFAULT_REPEAT
BENCH_TIMEOUT_S = 1800


def bench_summary(repo_root: Path, out_dir: Path, repeat: int) -> dict[str, Any] | None:
    """Run ``python -m pare bench phase1`` in a fresh process; ``None`` if it did not finish."""
    cmd = [
        sys.executable,
        "-m",
        "pare",
        "--json",
        "bench",
        "phase1",
        "--repeat",
        str(repeat),
        "--out-dir",
        str(out_dir),
    ]
    try:
        done = subprocess.run(  # nosec B603
            cmd,
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=BENCH_TIMEOUT_S,
            check=False,
        )
        summary = json.loads(done.stdout)["summary"]
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return None
    return summary if isinstance(summary, dict) else None


def load_recognition_baseline(path: Path) -> float | None:
    """The accepted recognition p95 (``[recognition_baseline]``), or ``None``."""
    import tomllib

    if not path.is_file():
        return None
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    entry = data.get("recognition_baseline", {})
    if not str(entry.get("approved_by", "")).strip() or "latency_ms_p95" not in entry:
        return None
    return float(entry["latency_ms_p95"])


def recognition_extension(
    ctx: CollectContext, baseline_file: Path
) -> tuple[MetricValue, dict[str, Any]]:
    """Phase 2 SC-074: recognition latency reported, and the 10% rule against its baseline."""
    from pare.bench.runner import REGRESSION_LIMIT
    from pare.evaluation.collectors.recognition_latency import bench

    data = bench(ctx)
    if data is None:
        return MetricValue(status="blocked", reason="recognition benchmark unavailable"), {}
    p95 = float(data["summary"]["latency_ms_p95"])
    accepted = load_recognition_baseline(baseline_file)
    info: dict[str, Any] = {
        "latency_ms_p95": p95,
        "accepted_p95": accepted,
        "limit_ratio": REGRESSION_LIMIT,
    }
    if accepted is None:
        info["regression_ratio"] = MetricValue(
            status="blocked", reason="no accepted recognition baseline in reference-machine.toml"
        )
    else:
        info["regression_ratio"] = MetricValue(observed=round(p95 / accepted, 6))
    return MetricValue(observed=p95 > 0), info


def collect(ctx: CollectContext) -> Evidence:
    summary = summarize(ctx)
    if summary is None:
        return blocked(NAME, "no successful conversions")
    fingerprint = environment_fingerprint(ctx.repo_root)
    complete = all(summary[k] > 0 for k in ("latency_ms_p95", "rtf_p95", "peak_rss_bytes"))
    baseline_file = ctx.repo_root / "benchmarks" / "reference-machine.toml"
    baseline, approvals = load_baseline(baseline_file)
    bench = bench_summary(ctx.repo_root, ctx.work_dir / "bench", BENCH_REPEAT)
    if bench is None:
        comparison = Comparison(None, reason="the benchmark subprocess did not finish")
    else:
        comparison = compare_to_baseline(bench, baseline, approvals=approvals)
    if comparison.passed is None:
        regression = MetricValue(status="blocked", reason=comparison.reason)
    else:
        regression = MetricValue(observed=comparison.effective_ratio)
    metrics = {
        "resources_reported": MetricValue(observed=complete),
        "max_regression_ratio": regression,
    }
    recognition: dict[str, Any] | None = None
    if ctx.inputs.get("corpus_pin"):
        metrics["recognition_latency_reported"], recognition = recognition_extension(
            ctx, baseline_file
        )
        if "regression_ratio" in recognition:
            metrics["max_recognition_regression_ratio"] = recognition.pop("regression_ratio")
    return Evidence(
        collector=NAME,
        status="ok",
        metrics=metrics,
        evidence=["benchmarks/reference-machine.toml"],
        details={
            "resources": summary,
            "benchmark": bench,
            "fingerprint": fingerprint.model_dump(mode="json"),
            "regression": comparison.to_dict(),
            "threads_used": fingerprint.threads_used,
            "recognition": recognition,
        },
    )
