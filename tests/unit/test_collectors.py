"""Evidence collectors and gate evaluation edge cases (FR-055..FR-058)."""

from __future__ import annotations

import json
import shutil
import textwrap
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.config.loader import config_from_dict
from pare.corpus.freeze import freeze, mark_compromised, store_frozen
from pare.corpus.registry import CorpusStore
from pare.corpus.splits import SplitPolicy, assign_splits
from pare.errors import ConfigError
from pare.evaluation.collectors import (
    baselines,
    codec_conformance,
    corpus_smoke,
    coverage,
    data_integrity,
    environment,
    governance,
    offline_guard,
    quantization,
    resources,
    tests_summary,
    timing,
)
from pare.evaluation.collectors.base import CollectContext, Conversion, Evidence, MetricValue
from pare.evaluation.gate import (
    default_gate_config,
    detect_capabilities,
    evaluate_criterion,
    run_gate,
    run_tests,
)
from pare.evaluation.render_md import render_markdown
from pare.evaluation.report_schema import (
    EvidenceReport,
    GateCriterion,
    GateDefinition,
    load_gate,
)

ROOT = Path(__file__).resolve().parents[2]

JUNIT = textwrap.dedent(
    """\
    <?xml version="1.0" encoding="utf-8"?>
    <testsuites><testsuite name="pytest">
      <testcase classname="tests.codec.test_a" name="ok"/>
      <testcase classname="tests.codec.test_a" name="bad"><failure message="x"/></testcase>
      <testcase classname="tests.unit.test_b" name="err"><error message="y"/></testcase>
      <testcase classname="tests.unit.test_b" name="blocked">
        <skipped type="pytest.skip" message="BLOCKED: tool missing"/></testcase>
      <testcase classname="tests.unit.test_b" name="plain">
        <skipped type="pytest.skip" message="not on this OS"/></testcase>
      <testcase classname="tests.unit.test_b" name="xf">
        <skipped type="pytest.xfail" message="expected"/></testcase>
    </testsuite></testsuites>
    """
)


def _ctx(tmp_path: Path, runs: dict[str, list[Conversion]] | None = None, **kw: Any) -> Any:
    ctx = CollectContext(ROOT, tmp_path / "work", config_from_dict({}, tmp_path), {}, **kw)
    if runs is not None:
        ctx._runs.update(runs)
    return ctx


def test_junit_parsing(tmp_path: Path) -> None:
    path = tmp_path / "junit.xml"
    path.write_text(JUNIT, encoding="utf-8")
    summary = tests_summary.parse_junit(path)
    assert {
        k: summary[k] for k in ("collected", "passed", "failed", "skipped", "xfail", "blocked")
    } == {"collected": 6, "passed": 1, "failed": 2, "skipped": 2, "xfail": 1, "blocked": 1}
    codec_only = tests_summary.junit_metric(path, prefixes=("tests.codec",))
    assert (codec_only.observed, codec_only.denominator, codec_only.skipped_mandatory) == (1, 2, 0)
    assert tests_summary.junit_metric(None).status == "blocked"
    assert tests_summary.collect(_ctx(tmp_path)).status == "blocked"
    ok = tests_summary.collect(_ctx(tmp_path, junit_path=path))
    assert ok.metrics["tests_failed"].skipped_mandatory == 1


def test_coverage_summary_and_collector(tmp_path: Path) -> None:
    report = {
        "files": {
            "src/pare/pxr/a.py": {
                "summary": {
                    "num_statements": 10,
                    "covered_lines": 9,
                    "num_branches": 4,
                    "covered_branches": 4,
                }
            },
            "src/pare/corpus/b.py": {
                "summary": {
                    "num_statements": 10,
                    "covered_lines": 5,
                    "num_branches": 0,
                    "covered_branches": 0,
                }
            },
            "src/pare/__init__.py": {"summary": {"num_statements": 2, "covered_lines": 2}},
            "other/c.py": {"summary": {"num_statements": 5, "covered_lines": 0}},
        }
    }
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    figures = coverage.summarize_coverage(path)
    assert figures["core_line"] == 0.9 and figures["core_branch"] == 1.0
    assert figures["project_line"] == round(16 / 22, 4)
    blocked = coverage.collect(_ctx(tmp_path))
    assert blocked.metrics["core_line"].status == "blocked"
    junit = tmp_path / "junit.xml"
    junit.write_text(JUNIT, encoding="utf-8")
    full = coverage.collect(_ctx(tmp_path, junit_path=junit, coverage_path=path))
    assert full.metrics["core_line"].observed == 0.9
    assert full.metrics["core_line"].denominator == 10  # statements
    assert full.metrics["core_branch"].denominator == 4  # branches, not statements
    assert full.metrics["project_line"].denominator == 22
    assert full.details["tests"]["failed"] == 2


def test_collectors_block_without_conversions(tmp_path: Path) -> None:
    ctx = _ctx(tmp_path, runs={"a": []})
    for module in (quantization, resources, baselines, offline_guard, environment):
        assert module.collect(ctx).status == "blocked", module.NAME
    assert resources.summarize(ctx) is None


def test_timing_records_failed_conversion(tmp_path: Path) -> None:
    failed = Conversion("tone-1000hz-1s.wav", ROOT / "x.wav", None, "E-AUDIO-EMPTY", 0.0)
    evidence = timing.collect(_ctx(tmp_path, runs={"a": [failed]}))
    assert evidence.metrics["timing_correct_rate"].numerator == 0
    assert evidence.details["rows"][0]["problem"] == "E-AUDIO-EMPTY"


def test_codec_evidence_missing(tmp_path: Path) -> None:
    fake_root = tmp_path / "repo"
    (fake_root / "artifacts" / "codec").mkdir(parents=True)
    shutil.copytree(ROOT / "fixtures" / "pxr-golden", fake_root / "fixtures" / "pxr-golden")
    ctx = CollectContext(fake_root, tmp_path / "w", config_from_dict({}, tmp_path), {})
    assert "roundtrip" in (codec_conformance.collect(ctx).reason or "")
    (fake_root / "artifacts" / "codec" / "roundtrip.jsonl").write_text(
        '{"result": "exact"}\n', encoding="utf-8"
    )
    partial = codec_conformance.collect(ctx)
    assert partial.status == "blocked" and "differential" in (partial.reason or "")
    assert partial.details["golden"]["exact"] == partial.details["golden"]["total"] > 0


def _loader_for(root: Path) -> Any:
    from pare.corpus import load_manifest
    from pare.corpus.voices import load_voices

    return lambda path: load_manifest(path, voices=load_voices(root / "configs" / "voices"))


def test_corpus_smoke_replay_refuses_pending_voices(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_root = tmp_path / "repo"
    (fake_root / "fixtures" / "speech-smoke" / "tts").mkdir(parents=True)
    shutil.copytree(ROOT / "configs", fake_root / "configs")
    voices = fake_root / "configs" / "voices" / "piper.toml"
    voices.write_text(
        voices.read_text(encoding="utf-8").replace(
            'rights_status = "approved"', 'rights_status = "pending"'
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(corpus_smoke, "load_manifest", _loader_for(fake_root))
    ctx = CollectContext(fake_root, tmp_path / "w", config_from_dict({}, tmp_path), {})
    ok, reason, _ = corpus_smoke._replay(ctx)
    assert ok is False and "E-MANIFEST-VOICE" in (reason or "")


def test_data_integrity_with_splits_and_human_fixture(tmp_path: Path, make_sample: Any) -> None:
    fake_root = tmp_path / "repo"
    shutil.copytree(ROOT / "configs", fake_root / "configs")
    shutil.copytree(ROOT / "fixtures" / "pxr-golden", fake_root / "fixtures" / "pxr-golden")
    human = fake_root / "fixtures" / "human" / "speech-commands-subset"
    human.mkdir(parents=True)
    (human / "ATTRIBUTION.md").write_text("CC BY 4.0\n", encoding="utf-8")
    store = CorpusStore(tmp_path / "data")
    for i in range(6):
        sample = make_sample(f"smp_{i:03d}", "yes", f"g{i}")
        store.register_audio_sample(sample, 0.1 * np.sin(np.arange(4000) / (3 + i)))
    policy = SplitPolicy.model_validate(
        {
            "policy_id": "p",
            "salt": "audit",
            "proportions": {"reference": 0.5, "validation": 0.25, "test": 0.25},
        }
    )
    for sid in ("good", "bad"):
        store_frozen(freeze(assign_splits(store, policy, split_id=sid)), store)
    mark_compromised("bad", store, "test")
    assign_splits(store, policy, split_id="draft")
    cfg = config_from_dict({"paths": {"data_root": "data"}}, tmp_path)
    ctx = CollectContext(fake_root, tmp_path / "w", cfg, {})
    evidence = data_integrity.collect(ctx)
    assert evidence.status == "ok"
    assert evidence.metrics["integrity_checks_rate"].observed == 1.0
    assert {a["split_id"] for a in evidence.details["frozen_splits"]} == {"good", "bad"}
    (fake_root / "configs" / "rights" / "broken.toml").write_text("x = 1\n", encoding="utf-8")
    broken = data_integrity.collect(ctx)
    assert broken.details["checks"]["rights_records_valid"] is False


def test_environment_with_accepted_baseline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pare.bench.runner import Baseline

    accepted = Baseline(latency_ms_p95=1e9, peak_rss_bytes=10**12, env_fingerprint_id="sha256:x")
    monkeypatch.setattr(environment, "load_baseline", lambda _p: (accepted, []))
    ctx = _ctx(tmp_path)
    ctx._runs["a"] = ctx._convert_all("a", ["tone-1000hz-1s.wav"], "signals")
    evidence = environment.collect(ctx)
    regression = evidence.metrics["max_regression_ratio"]
    assert regression.status == "ok" and regression.observed is not None
    assert regression.observed <= 1.0


def test_governance_without_front_matter(tmp_path: Path) -> None:
    assert governance.collect_governance(tmp_path / "none.md").status == "blocked"
    plain = tmp_path / "plain.md"
    plain.write_text("# no front matter\n", encoding="utf-8")
    assert governance.front_matter(plain) == {}


def _criterion(**kw: Any) -> GateCriterion:
    base = {"id": "X", "evidence": "e", "metric": "m", "op": "==", "threshold": 1.0}
    return GateCriterion.model_validate({**base, **kw})


@pytest.mark.parametrize(
    ("op", "threshold", "observed", "status"),
    [
        ("<", 2, 1, "PASS"),
        (">", 2, 1, "FAIL"),
        (">=", 1, 1, "PASS"),
        ("==", True, 1, "FAIL"),
        ("==", True, True, "PASS"),
        ("<=", 0.5, 0.75, "FAIL"),
    ],
)
def test_comparisons(op: str, threshold: Any, observed: Any, status: str) -> None:
    evidence = Evidence(collector="e", status="ok", metrics={"m": MetricValue(observed=observed)})
    result = evaluate_criterion(_criterion(op=op, threshold=threshold), evidence, {})
    assert result.status == status


def test_criterion_blocked_variants() -> None:
    missing = Evidence(collector="e", status="ok")
    assert evaluate_criterion(_criterion(), missing, {}).status == "BLOCKED"
    unmeasured = Evidence(collector="e", status="ok", metrics={"m": MetricValue()})
    assert evaluate_criterion(_criterion(), unmeasured, {}).status == "BLOCKED"
    odd = Evidence(
        collector="e",
        status="ok",
        metrics={"m": MetricValue(observed=1.0, numerator=5, denominator=3)},
    )
    assert evaluate_criterion(_criterion(), odd, {}).uncertainty is None


def test_gate_definition_validation(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="required"):
        GateCriterion.model_validate({"id": "X", "evidence": "e"})
    assert (
        GateCriterion.model_validate({"id": "O", "evidence": "e", "owner_approval": True}).checks()
        == []
    )
    crit = {"id": "A", "evidence": "e", "metric": "m", "op": "==", "threshold": 1}
    with pytest.raises(ValueError, match="unique"):
        GateDefinition.model_validate(
            {
                "gate_id": "g",
                "gate_version": "1",
                "phase": 1,
                "spec_ref": "s",
                "criteria": [crit, crit],
            }
        )
    bad = tmp_path / "bad.toml"
    bad.write_text("gate_id = 1\n", encoding="utf-8")
    with pytest.raises(ConfigError) as info:
        load_gate(bad)
    assert info.value.code == "E-GATE-CONFIG"
    with pytest.raises(ConfigError):
        default_gate_config(9, ROOT)
    with pytest.raises(ConfigError, match="another phase"):
        run_gate(2, gate_config=ROOT / "configs" / "gates" / "phase1.toml", out_dir=tmp_path)
    assert set(detect_capabilities()) == {"reference_codec", "piper", "espeak_ng"}


def test_report_requires_environment_and_renders_checks(tmp_path: Path) -> None:
    fixtures = ROOT / "tests" / "gate" / "fixtures"
    report = run_gate(
        1,
        gate_config=fixtures / "gate.toml",
        out_dir=tmp_path / "o",
        evidence_dir=fixtures / "pass",
    )
    data = report.model_dump(mode="json")
    data["environment"] = {}
    with pytest.raises(ValueError, match="env_fingerprint_id"):
        EvidenceReport.model_validate(data)
    assert "Status: PASS" in render_markdown(report)


def test_run_tests_writes_junit_and_coverage(tmp_path: Path) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    (project / "test_tiny.py").write_text(
        "import pare\n\ndef test_ok():\n    assert pare.__name__ == 'pare'\n", encoding="utf-8"
    )
    junit, cov = run_tests(tmp_path / "out", project, "not network")
    assert tests_summary.parse_junit(junit)["passed"] == 1
    assert cov.is_file()


def test_environment_regression_uses_the_bench_workload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pare.bench.runner import Baseline

    calls: list[dict[str, Any]] = []

    def fake_bench(repo_root: Path, out_dir: Path, repeat: int) -> dict[str, Any]:
        calls.append({"repo_root": repo_root, "repeat": repeat})
        return {"latency_ms_p95": 11.0, "peak_rss_bytes": 100, "latency_ms_p50": 9.0}

    baseline = Baseline(latency_ms_p95=10.0, peak_rss_bytes=100, env_fingerprint_id="sha256:x")
    monkeypatch.setattr(environment, "bench_summary", fake_bench)
    monkeypatch.setattr(environment, "load_baseline", lambda _p: (baseline, []))
    ctx = _ctx(tmp_path)
    ctx._runs["a"] = ctx._convert_all("a", ["tone-1000hz-1s.wav"], "signals")
    evidence = environment.collect(ctx)
    assert calls == [{"repo_root": ROOT, "repeat": environment.BENCH_REPEAT}]
    assert evidence.metrics["max_regression_ratio"].observed == 1.1  # 11.0 / 10.0
    assert evidence.details["benchmark"]["latency_ms_p95"] == 11.0
    monkeypatch.setattr(environment, "bench_summary", lambda *_a: None)
    failed = environment.collect(ctx).metrics["max_regression_ratio"]
    assert failed.status == "blocked" and "benchmark" in (failed.reason or "")


def test_bench_summary_runs_in_a_fresh_process(tmp_path: Path) -> None:
    summary = environment.bench_summary(ROOT, tmp_path / "bench", 1)
    assert summary is not None
    assert summary["latency_ms_p95"] > 0 and summary["peak_rss_bytes"] > 0
    assert (tmp_path / "bench" / "bench-phase1.json").is_file()
