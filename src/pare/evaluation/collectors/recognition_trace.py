"""SC-205 and SC-208 (contracts/gate-phase2.md).

* SC-205: every test result carries ranked candidates, dictionary and algorithm versions and its
  rejection fields; an offline WAV-to-result recognition attempts no network operation; two
  dictionary builds are identical.
* SC-208: every formal (clean, ``primary:pxr``) recognition opened only its input PXR and sidecar
  - the dictionary is resident and read before the trials. ``recognition-trace.jsonl`` lists the
  files each recognition opened.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pare.evaluation.collectors._phase2 import select
from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked
from pare.evaluation.collectors.dictionary_reproducibility import builds_identical
from pare.evaluation.phase2 import Phase2Results, results_for
from pare.evaluation.scoring import TrialOutcome

NAME = "recognition_trace"


def allowed_files(sample_wav_sha: str) -> set[str]:
    hex_ = sample_wav_sha.removeprefix("sha256:")
    return {f"{hex_}.pxr", f"{hex_}.pxr.meta.json"}


def evaluate(
    outcomes: Sequence[TrialOutcome],
    wav_of: dict[str, str],
    *,
    offline: dict[str, Any] | None,
    builds: Sequence[dict[str, Any]],
) -> tuple[Evidence, list[dict[str, Any]]]:
    formal = select(outcomes, condition="clean")
    trace = []
    clean = 0
    for o in formal:
        allowed = allowed_files(wav_of.get(o.trial.sample_id, ""))
        ok = bool(o.opened) and set(o.opened) <= allowed
        clean += ok
        trace.append(
            {
                "sample_id": o.trial.sample_id,
                "files_opened": list(o.opened),
                "only_pxr_and_sidecar": ok,
            }
        )
    complete = sum(1 for o in formal if o.complete)
    metrics = {
        "results_complete_rate": (
            MetricValue(
                observed=round(complete / len(formal), 6),
                numerator=complete,
                denominator=len(formal),
            )
            if formal
            else MetricValue(status="blocked", reason="no formal test results")
        ),
        "formal_results_trace_clean_rate": (
            MetricValue(
                observed=round(clean / len(formal), 6), numerator=clean, denominator=len(formal)
            )
            if formal
            else MetricValue(status="blocked", reason="no formal test results")
        ),
        "offline_e2e_passed": (
            MetricValue(observed=bool(offline["passed"]))
            if offline is not None
            else MetricValue(status="blocked", reason="no input for the offline check")
        ),
        "dictionary_builds_identical": builds_identical(builds),
    }
    details = {"offline_e2e": offline, "n_formal": len(formal)}
    return Evidence(collector=NAME, status="ok", metrics=metrics, details=details), trace


def offline_e2e(results: Phase2Results, work: Path) -> dict[str, Any] | None:
    """WAV in, result out, with network disabled in config and every socket event recorded."""
    from pare.errors import NetworkDisabledError
    from pare.guards.file_audit import record_network
    from pare.guards.network import require_network
    from pare.matching.registry import get_matcher
    from pare.recognition import recognise

    if results.store is None or results.dictionary is None or not results.pin:
        raise RuntimeError("the end-to-end check needs prepared Phase 2 results")
    tests = sorted(
        (o for o in results.outcomes() if o.condition == "clean" and o.trial.category == "invocab"),
        key=lambda o: o.trial.sample_id,
    )
    if not tests:
        return None
    sample = results.store.get_sample(tests[0].trial.sample_id)
    wav = work / "offline-e2e.wav"
    wav.parent.mkdir(parents=True, exist_ok=True)
    wav.write_bytes(results.store.read_audio(sample.checksums["wav"]))
    if results.cfg is None:
        raise RuntimeError("the end-to-end check needs the project configuration")
    try:
        require_network(results.cfg, allow_network=False, purpose="offline check")
        network_disabled = False
    except NetworkDisabledError:
        network_disabled = True
    with record_network() as events:
        result = recognise(
            wav,
            results.dictionary,
            matcher=get_matcher(results.pin.matcher),
            rule=results.rules.get("primary:pxr"),
            cfg=results.cfg,
        )
    return {
        "input": sample.sample_id,
        "outcome": result.outcome,
        "top_word": result.candidates[0].word if result.candidates else None,
        "network_disabled": network_disabled,
        "network_events": sorted(set(events)),
        "passed": network_disabled and not events and bool(result.candidates),
    }


def collect(ctx: CollectContext) -> Evidence:
    results = results_for(ctx)
    if results.status != "ok" or results.store is None:
        return blocked(NAME, results.reason or "phase 2 inputs unavailable")
    outcomes = results.outcomes()
    wav_of = {
        o.trial.sample_id: results.store.get_sample(o.trial.sample_id).checksums["wav"]
        for o in outcomes
        if o.condition == "clean"
    }
    evidence, trace = evaluate(
        outcomes,
        wav_of,
        offline=offline_e2e(results, ctx.work_dir / "offline"),
        builds=results.dictionary_builds,
    )
    path = ctx.out_dir / "recognition-trace.jsonl"
    path.write_text(
        "".join(json.dumps(t, sort_keys=True) + "\n" for t in trace), encoding="utf-8", newline="\n"
    )
    evidence.evidence = [ctx.rel(path)]
    return evidence
