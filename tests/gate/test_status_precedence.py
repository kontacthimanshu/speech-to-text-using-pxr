"""T112 - gate status precedence, denominators, requires, skips and owner-only statuses."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from pare.evaluation.collectors.base import Evidence, MetricValue
from pare.evaluation.collectors.governance import collect_governance
from pare.evaluation.gate import evaluate, load_evidence_dir
from pare.evaluation.report_schema import (
    CriterionResult,
    GateDefinition,
    load_gate,
    overall_status,
)

FIXTURES = Path(__file__).with_name("fixtures")


def _gate() -> GateDefinition:
    return load_gate(FIXTURES / "gate.toml")[0]


def _run(name: str, capabilities: dict[str, bool] | None = None) -> list[CriterionResult]:
    return evaluate(_gate(), load_evidence_dir(FIXTURES / name), capabilities or {})


def _by_id(results: list[CriterionResult]) -> dict[str, CriterionResult]:
    return {r.id: r for r in results}


@pytest.mark.parametrize(
    ("bundle", "expected"),
    [("pass", "PASS"), ("fail", "FAIL"), ("blocked", "BLOCKED"), ("undercount", "FAIL")],
)
def test_bundles(bundle: str, expected: str) -> None:
    results = _run(bundle)
    status, awaiting = overall_status(results)
    assert status == expected
    assert awaiting == ["X-OWNER"]


def test_undercount_is_fail_with_reason() -> None:
    rate = _by_id(_run("undercount"))["X-RATE"]
    assert rate.status == "FAIL" and rate.denominator == 999
    assert "min_denominator" in (rate.reason or "")


def test_precedence_fail_over_blocked() -> None:
    evidence = load_evidence_dir(FIXTURES / "blocked")
    evidence["quantization"] = load_evidence_dir(FIXTURES / "fail")["quantization"]
    results = evaluate(_gate(), evidence, {})
    assert {r.status for r in results} == {"BLOCKED", "FAIL", "PENDING_OWNER"}
    assert overall_status(results)[0] == "FAIL"


def test_missing_evidence_is_blocked() -> None:
    results = evaluate(_gate(), {}, {})
    assert _by_id(results)["X-RATE"].status == "BLOCKED"
    assert overall_status(results)[0] == "BLOCKED"


def test_unmet_requires_is_blocked() -> None:
    gate = _gate()
    rate = gate.criteria[0].model_copy(update={"requires": ["reference_codec"]})
    gate = gate.model_copy(update={"criteria": [rate, *gate.criteria[1:]]})
    evidence = load_evidence_dir(FIXTURES / "pass")
    assert _by_id(evaluate(gate, evidence, {"reference_codec": False}))["X-RATE"].status == (
        "BLOCKED"
    )
    assert _by_id(evaluate(gate, evidence, {"reference_codec": True}))["X-RATE"].status == "PASS"


def test_skipped_mandatory_tests_block() -> None:
    evidence = load_evidence_dir(FIXTURES / "pass")
    metric = evidence["codec_conformance"].metrics["exact_roundtrip_rate"]
    evidence["codec_conformance"].metrics["exact_roundtrip_rate"] = metric.model_copy(
        update={"skipped_mandatory": 2}
    )
    result = _by_id(evaluate(_gate(), evidence, {}))["X-RATE"]
    assert result.status == "BLOCKED" and "skipped" in (result.reason or "")


def test_owner_criterion_is_always_pending_and_never_decides() -> None:
    evidence = load_evidence_dir(FIXTURES / "pass")
    evidence["release_approval"] = Evidence(
        collector="release_approval",
        status="ok",
        metrics={"approved": MetricValue(observed=True)},
    )
    results = evaluate(_gate(), evidence, {})
    assert _by_id(results)["X-OWNER"].status == "PENDING_OWNER"
    assert overall_status(results) == ("PASS", ["X-OWNER"])


def test_pending_owner_only_for_owner_criteria() -> None:
    with pytest.raises(ValidationError):
        CriterionResult(id="SC-101", requirements=[], status="PENDING_OWNER")
    CriterionResult(id="SC-076", requirements=[], status="PENDING_OWNER", owner_approval=True)
    with pytest.raises(ValidationError):  # owner criteria are never PASS
        CriterionResult(id="SC-076", requirements=[], status="PASS", owner_approval=True)


def test_governance_blocks_until_owner_accepts(tmp_path: Path) -> None:
    record = tmp_path / "0001.md"
    record.write_text(
        '---\nstatus: PROPOSED\ndecision: ""\ndecided_by: ""\ndate: ""\n---\n# x\n',
        encoding="utf-8",
    )
    evidence = collect_governance(record)
    assert evidence.status == "blocked" and "ACCEPTED" in (evidence.reason or "")
    record.write_text(
        '---\nstatus: ACCEPTED\ndecision: "A"\ndecided_by: "owner"\ndate: "2026-12-05"\n---\n',
        encoding="utf-8",
    )
    accepted = collect_governance(record)
    assert accepted.status == "ok"
    assert accepted.metrics["owner_decision_accepted"].observed is True
    assert accepted.details["codec_backend_option"] == "A"
    record.write_text('---\nstatus: ACCEPTED\ndecided_by: ""\ndate: ""\n---\n', encoding="utf-8")
    assert collect_governance(record).status == "blocked"


def test_real_decision_record_is_blocked_not_pending() -> None:
    root = Path(__file__).resolve().parents[2]
    evidence = collect_governance(root / "docs" / "decisions" / "0001-increment-001-scope.md")
    gate = load_gate(root / "configs" / "gates" / "phase1.toml")[0]
    gov = [c for c in gate.criteria if c.id == "GOV-001"]
    results = evaluate(gate.model_copy(update={"criteria": gov}), {"governance": evidence}, {})
    # The coding agent never accepts the decision: until the owner does, GOV-001 is BLOCKED.
    assert results[0].status == ("PASS" if evidence.status == "ok" else "BLOCKED")
    assert results[0].status != "PENDING_OWNER"
