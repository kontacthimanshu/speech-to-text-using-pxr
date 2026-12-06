"""SC-206 (reported, non-gating): WAV-to-result latency p95 <= 2.0 s on the declared workload -
``pare bench recognise`` in a fresh process, 1 warm-up and 20 timed repeats per input, with the
pinned corpus's dictionary and frozen rule and its first 5 clean in-vocabulary test WAVs."""

from __future__ import annotations

import json
import subprocess  # nosec B404
import sys
from typing import Any

from pare.bench.runner import DEFAULT_REPEAT, RECOGNISE_INPUTS
from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked
from pare.evaluation.phase2 import results_for

NAME = "recognition_latency"
CACHE_KEY = "bench_recognise"
TIMEOUT_S = 3600


def bench(ctx: CollectContext) -> dict[str, Any] | None:
    """Run (once per gate run) the recognition benchmark; ``None`` if unavailable."""
    if CACHE_KEY in ctx.cache:
        cached: dict[str, Any] | None = ctx.cache[CACHE_KEY]
        return cached
    results = results_for(ctx)
    data: dict[str, Any] | None = None
    if results.status == "ok" and results.store is not None and results.work_dir is not None:
        work = ctx.work_dir / "bench-recognise"
        inputs_dir = work / "inputs"
        inputs_dir.mkdir(parents=True, exist_ok=True)
        tests = sorted(
            (
                o
                for o in results.outcomes()
                if o.condition == "clean"
                and o.trial.category == "invocab"
                and o.trial.source == "synthetic"
            ),
            key=lambda o: o.trial.sample_id,
        )[:RECOGNISE_INPUTS]
        inputs = []
        for o in tests:
            sample = results.store.get_sample(o.trial.sample_id)
            path = inputs_dir / f"{sample.sample_id}.wav"
            path.write_bytes(results.store.read_audio(sample.checksums["wav"]))
            inputs.append(str(path))
        rule = results.work_dir / "rules"
        rules = sorted(rule.glob("*primary-pxr.json"))
        cmd = [
            sys.executable,
            "-m",
            "pare",
            "--json",
            "bench",
            "recognise",
            "--dict",
            str(results.dictionary_builds[0]["path"]),
            "--repeat",
            str(DEFAULT_REPEAT),
            "--out-dir",
            str(work),
            "--inputs",
            *inputs,
        ]
        if rules:
            cmd += ["--rule", str(rules[0])]
        try:
            done = subprocess.run(  # nosec B603
                cmd,
                cwd=ctx.repo_root,
                capture_output=True,
                text=True,
                timeout=TIMEOUT_S,
                check=False,
            )
            parsed = json.loads(done.stdout)
            data = parsed if isinstance(parsed, dict) and "summary" in parsed else None
        except (OSError, subprocess.TimeoutExpired, ValueError):
            data = None
    ctx.cache[CACHE_KEY] = data
    return data


def evaluate(data: dict[str, Any] | None) -> Evidence:
    if data is None:
        return blocked(NAME, "the recognition benchmark did not run")
    s = data["summary"]
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={
            "latency_ms_p95": MetricValue(observed=s["latency_ms_p95"], denominator=data["runs"]),
            "latency_ms_p50": MetricValue(observed=s["latency_ms_p50"], denominator=data["runs"]),
        },
        details=data,
    )


def collect(ctx: CollectContext) -> Evidence:
    results = results_for(ctx)
    if results.status != "ok":
        return blocked(NAME, results.reason or "phase 2 inputs unavailable")
    return evaluate(bench(ctx))
