"""SC-073: float32 log-Mel versus PXR - storage, quantization error and runtime trade-offs,
including unfavourable results."""

from __future__ import annotations

from typing import Any

from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked
from pare.evaluation.conversion_metrics import measure

NAME = "baselines"


def collect(ctx: CollectContext) -> Evidence:
    rows: list[dict[str, Any]] = []
    weaknesses = []
    for c in ctx.conversions("a"):
        if c.record is None or not c.record.pxr_path:
            continue
        m = measure(c.record, c.wav)
        timings = c.record.timings_ms
        features_ms = round(float(timings.get("stft", 0.0) + timings.get("mel", 0.0)), 3)
        row = {
            "file": c.name,
            "float32_bytes": m.float_bytes,
            "float32_npy_bytes": m.npy_bytes,
            "pxr_bytes": m.pxr_bytes,
            "literal_only_bytes": m.pxr_literal_only_bytes,
            "compression_vs_float32": round(m.compression_ratio_vs_float32, 4),
            "compression_vs_literal": round(m.compression_ratio_vs_literal, 4),
            "mean_abs_error_db": round(m.quantization.mean_abs_error_db, 6),
            "features_ms": features_ms,
            "encode_ms": round(m.encode_ms, 3),
            "verify_ms": round(m.verify_ms, 3),
        }
        rows.append(row)
        if m.pxr_bytes >= m.float_bytes:
            weaknesses.append(
                f"{c.name}: PXR ({m.pxr_bytes} B) is not smaller than float32 ({m.float_bytes} B)"
            )
        if m.encode_ms + m.verify_ms > features_ms > 0:
            weaknesses.append(f"{c.name}: PXR encode+verify is slower than feature extraction")
    if not rows:
        return blocked(NAME, "no successful conversions")
    totals = {
        k: sum(r[k] for r in rows)
        for k in ("float32_bytes", "float32_npy_bytes", "pxr_bytes", "literal_only_bytes")
    }
    weaknesses.append(
        "quantization to 8 bits is lossy: mean in-range error is reported per "
        "fixture; PXR does not preserve the waveform"
    )
    metrics = {"baselines_reported": MetricValue(observed=True, denominator=len(rows))}
    details: dict[str, Any] = {"totals": totals, "rows": rows}
    if ctx.inputs.get("corpus_pin"):
        # Phase 2 extension of SC-073: the four recognition representations on identical trials.
        from pare.evaluation.collectors.representation_comparison import compared

        metrics["representations_compared"], details["representations"] = compared(ctx)
    return Evidence(
        collector=NAME,
        status="ok",
        metrics=metrics,
        evidence=["fixtures/signals"],
        details=details,
        weaknesses=weaknesses,
    )
