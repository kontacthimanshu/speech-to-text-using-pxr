"""Latency, real-time factor, peak memory and storage over the fixture conversions (SC-074/107)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np

from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked
from pare.evaluation.conversion_metrics import measure

NAME = "resources"


def percentile(values: list[float], q: float) -> float:
    return round(float(np.percentile(np.asarray(values, dtype=np.float64), q)), 3)


def summarize(ctx: CollectContext) -> dict[str, Any] | None:
    done = [c for c in ctx.conversions("a") if c.record is not None and c.record.pxr_path]
    if not done:
        return None
    latency = [c.elapsed_s * 1000.0 for c in done]
    rtf = [
        c.elapsed_s / float(Decimal(c.record.original_duration_s or "0") or Decimal(1))
        for c in done
        if c.record is not None
    ]
    sizes = {
        "wav_bytes": 0,
        "pxr_bytes": 0,
        "float32_npy_bytes": 0,
        "literal_only_bytes": 0,
        "float32_bytes": 0,
    }
    for c in done:
        if c.record is None:
            continue
        m = measure(c.record, c.wav)
        sizes["wav_bytes"] += m.wav_bytes
        sizes["pxr_bytes"] += m.pxr_bytes
        sizes["float32_npy_bytes"] += m.npy_bytes
        sizes["float32_bytes"] += m.float_bytes
        sizes["literal_only_bytes"] += m.pxr_literal_only_bytes
    return {
        "conversions": len(done),
        "latency_ms_p50": percentile(latency, 50),
        "latency_ms_p95": percentile(latency, 95),
        "rtf_p50": round(percentile(rtf, 50), 6),
        "rtf_p95": round(percentile(rtf, 95), 6),
        "peak_rss_bytes": max(c.record.peak_rss_bytes for c in done if c.record is not None),
        "sizes": sizes,
    }


def collect(ctx: CollectContext) -> Evidence:
    summary = summarize(ctx)
    if summary is None:
        return blocked(NAME, "no successful conversions")
    complete = all(summary[k] > 0 for k in ("latency_ms_p95", "rtf_p95", "peak_rss_bytes"))
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={"resources_reported": MetricValue(observed=complete)},
        evidence=[ctx.rel(Path(ctx.fixtures / "signals"))],
        details=summary,
    )
