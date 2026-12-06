"""SC-204: no crash on silence or non-speech (every condition); moderate-noise accuracy measured
and reported (white and real background noise at 10 dB SNR, seeded)."""

from __future__ import annotations

from collections.abc import Sequence

from pare.evaluation.collectors._phase2 import not_recognised, rate_of, select, top1
from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked
from pare.evaluation.phase2 import results_for
from pare.evaluation.scoring import TrialOutcome

NAME = "robustness"


def evaluate(outcomes: Sequence[TrialOutcome], conditions: Sequence[str]) -> Evidence:
    nonspeech = [o for o in outcomes if o.trial.category == "nonspeech"]
    metrics: dict[str, MetricValue] = {}
    if nonspeech:
        crashes = sum(1 for o in nonspeech if o.outcome == "error")
        metrics["nonspeech_crashes"] = MetricValue(
            observed=crashes, numerator=crashes, denominator=len(nonspeech)
        )
    else:
        metrics["nonspeech_crashes"] = MetricValue(
            status="blocked", reason="no silence or non-speech test recordings"
        )
    metrics["nonspeech_rejected_rate"] = rate_of(
        select(nonspeech, condition="clean"), not_recognised, empty="no non-speech trials"
    )
    reported = []
    for cond in conditions:
        items = select(outcomes, sources=["synthetic"], category="invocab", condition=cond)
        metrics[f"top1_synthetic_{cond}"] = rate_of(items, top1, empty=f"{cond} not evaluated")
        reported.append(bool(items))
    metrics["noise_accuracy_reported"] = MetricValue(observed=bool(conditions) and all(reported))
    crashes_all = [o for o in outcomes if o.outcome == "error"]
    details = {
        "conditions": list(conditions),
        "crashes": [
            {"sample_id": o.trial.sample_id, "condition": o.condition, "error": o.error}
            for o in crashes_all
        ],
        "refused": sum(1 for o in outcomes if o.outcome == "refused"),
    }
    return Evidence(collector=NAME, status="ok", metrics=metrics, details=details)


def collect(ctx: CollectContext) -> Evidence:
    results = results_for(ctx)
    if results.status != "ok" or results.pin is None:
        return blocked(NAME, results.reason or "phase 2 inputs unavailable")
    return evaluate(results.outcomes(), results.pin.conditions)
