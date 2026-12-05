"""SC-107: the conversion report (quantization error, saturation, sizes, compression, speed), a
cache-only replay of the committed smoke corpus, and the codec/pipeline integration suites."""

from __future__ import annotations

import tempfile
from pathlib import Path

from pare.corpus import CachedProvider, CorpusStore, generate, load_manifest, plan
from pare.corpus.runner import Budget
from pare.errors import PareError
from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue
from pare.evaluation.collectors.resources import summarize
from pare.evaluation.collectors.tests_summary import junit_metric

NAME = "corpus_smoke"
SMOKE = Path("speech-smoke")
SUITES = ("tests.codec", "tests.integration", "codec.", "integration.")


def _replay(ctx: CollectContext) -> tuple[bool | None, str | None, dict[str, object]]:
    smoke = ctx.fixtures / SMOKE
    if not (smoke / "tts").is_dir():
        return (
            None,
            (
                "fixtures/speech-smoke not generated (T110 needs Piper and eSpeak NG "
                "installed locally; see docs/provider-setup.md)"
            ),
            {},
        )
    manifest_path = ctx.repo_root / "configs" / "corpus" / "smoke-words.manifest.toml"
    try:
        manifest = load_manifest(manifest_path)
        with tempfile.TemporaryDirectory(dir=ctx.work_dir) as tmp:
            run = generate(
                plan(manifest),
                CachedProvider(smoke),
                CorpusStore(Path(tmp)),
                budget=Budget.from_spec(manifest.budget),
                cache_root=smoke,
            )
    except PareError as exc:
        return False, f"{exc.code}: {exc}", {}
    return run.status == "completed", None, {"run_status": run.status, "counts": run.counts}


def collect(ctx: CollectContext) -> Evidence:
    smoke_ok, reason, smoke_details = _replay(ctx)
    suites = junit_metric(ctx.junit_path, prefixes=SUITES)
    observed = None
    if smoke_ok is not None and suites.status == "ok":
        observed = bool(smoke_ok and suites.observed == 0 and suites.skipped_mandatory == 0)
    metric = MetricValue(
        observed=observed,
        status="ok" if observed is not None else "blocked",
        reason=reason if smoke_ok is None else suites.reason,
        skipped_mandatory=suites.skipped_mandatory,
    )
    report = summarize(ctx)
    quantization = [
        c.record.quantization
        for c in ctx.conversions("a")
        if c.record is not None and c.record.quantization is not None
    ]
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={"smoke_and_integration_passed": metric},
        evidence=["fixtures/speech-smoke", "configs/corpus/smoke-words.manifest.toml"],
        details={
            "smoke": smoke_details,
            "conversion_report": report,
            "max_abs_error_normalized": max(
                (q.max_abs_error_normalized for q in quantization), default=None
            ),
            "clipped_values": sum(
                q.below_floor_count + q.above_ceiling_count for q in quantization
            ),
        },
    )
