"""Registered evidence collectors, keyed by the ``evidence`` name used in gate definitions."""

from __future__ import annotations

from pare.evaluation.collectors import (
    baselines,
    codec_conformance,
    conversion_fixtures,
    corpus_smoke,
    coverage,
    data_integrity,
    determinism,
    dictionary_reproducibility,
    environment,
    governance,
    offline_guard,
    quantization,
    recognition_accuracy,
    recognition_latency,
    recognition_trace,
    rejection,
    report_contract,
    representation_comparison,
    resources,
    robustness,
    tests_summary,
    timing,
    tone_localization,
)
from pare.evaluation.collectors.base import CollectContext, Collector, Evidence, MetricValue

COLLECTORS: dict[str, Collector] = {
    m.NAME: m.collect
    for m in (
        baselines,
        codec_conformance,
        conversion_fixtures,
        corpus_smoke,
        coverage,
        data_integrity,
        determinism,
        dictionary_reproducibility,
        environment,
        governance,
        offline_guard,
        quantization,
        recognition_accuracy,
        recognition_latency,
        recognition_trace,
        rejection,
        report_contract,
        representation_comparison,
        resources,
        robustness,
        tests_summary,
        timing,
        tone_localization,
    )
}

__all__ = ["COLLECTORS", "CollectContext", "Collector", "Evidence", "MetricValue"]
