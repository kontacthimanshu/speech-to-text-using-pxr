"""SC-207 (and the reproducibility half of SC-205): two dictionary builds from the same inputs are
byte-identical, and repeated recognitions of the same inputs give identical results.
Writes ``dictionary-reproducibility.json``."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked
from pare.evaluation.phase2 import Phase2Results, results_for

NAME = "dictionary_reproducibility"
REPEAT_INPUTS = 20


def builds_identical(builds: Sequence[dict[str, Any]]) -> MetricValue:
    if len(builds) < 2:
        return MetricValue(status="blocked", reason="fewer than two dictionary builds")
    first = builds[0]
    same = all(
        b["content_sha256"] == first["content_sha256"]
        and b["files_sha256"] == first["files_sha256"]
        for b in builds[1:]
    )
    return MetricValue(observed=same, numerator=int(same), denominator=1)


def evaluate(builds: Sequence[dict[str, Any]], repeats: Sequence[dict[str, Any]]) -> Evidence:
    identical = sum(1 for r in repeats if r["identical"])
    metrics = {
        "dictionary_builds_identical": builds_identical(builds),
        "recognition_repeat_identical_rate": (
            MetricValue(
                observed=round(identical / len(repeats), 6),
                numerator=identical,
                denominator=len(repeats),
            )
            if repeats
            else MetricValue(status="blocked", reason="no test inputs to repeat")
        ),
    }
    return Evidence(
        collector=NAME,
        status="ok",
        metrics=metrics,
        details={"builds": list(builds), "repeats": list(repeats)},
    )


def repeat_recognitions(results: Phase2Results, n: int = REPEAT_INPUTS) -> list[dict[str, Any]]:
    """Recognise the first ``n`` clean test inputs (by sample id) twice; compare the JSON."""
    from pare.corpus.pxr_store import CorpusPxr
    from pare.matching.registry import get_matcher
    from pare.recognition import recognise

    if results.store is None or results.dictionary is None or not results.pin:
        raise RuntimeError("repeat_recognitions needs prepared Phase 2 results")
    pxr = CorpusPxr(results.store.data_root)
    rule = results.rules.get("primary:pxr")
    trials = sorted({o.trial.sample_id for o in results.outcomes() if o.condition == "clean"})[:n]
    out = []
    for sample_id in trials:
        sample = results.store.get_sample(sample_id)
        docs = [
            recognise(
                pxr.pxr_path(sample),
                results.dictionary,
                sidecar=pxr.sidecar_path(sample),
                matcher=get_matcher(results.pin.matcher),
                rule=rule,
                cfg=results.cfg,
            ).to_json()
            for _ in range(2)
        ]
        out.append({"sample_id": sample_id, "identical": docs[0] == docs[1]})
    return out


def collect(ctx: CollectContext) -> Evidence:
    results = results_for(ctx)
    if results.status != "ok":
        return blocked(NAME, results.reason or "phase 2 inputs unavailable")
    evidence = evaluate(results.dictionary_builds, repeat_recognitions(results))
    path = ctx.out_dir / "dictionary-reproducibility.json"
    path.write_text(
        json.dumps(evidence.details, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    evidence.evidence = [ctx.rel(path)]
    return evidence
