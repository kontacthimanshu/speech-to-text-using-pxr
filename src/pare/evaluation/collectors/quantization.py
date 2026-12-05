"""SC-106: worst in-range quantization error over every fixture; clipped values counted apart."""

from __future__ import annotations

from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked
from pare.evaluation.conversion_metrics import aggregate_stats

NAME = "quantization"


def collect(ctx: CollectContext) -> Evidence:
    stats = [
        c.record.quantization
        for c in ctx.conversions("a")
        if c.record is not None and c.record.quantization is not None
    ]
    if not stats:
        return blocked(NAME, "no successful conversions to measure")
    total = aggregate_stats(stats)
    saturated = sum(
        c.record.saturated_samples or 0 for c in ctx.conversions("a") if c.record is not None
    )
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={
            "max_abs_error_normalized_in_range": MetricValue(
                observed=total.max_abs_error_normalized, denominator=total.in_range_count
            )
        },
        evidence=["fixtures/signals"],
        details={
            "in_range_count": total.in_range_count,
            "below_floor_count": total.below_floor_count,
            "above_ceiling_count": total.above_ceiling_count,
            "mean_abs_error_db": total.mean_abs_error_db,
            "pcm16_saturated_samples": saturated,
        },
    )
