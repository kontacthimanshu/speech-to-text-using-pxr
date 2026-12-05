"""T115 - configs/gates/phase1.toml carries every Phase 1 criterion with the spec's thresholds."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from pare.evaluation.report_schema import load_gate

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "configs" / "gates" / "phase1.toml"

#: id -> (metric, op, threshold, min_denominator, spec wording quoted from spec.md)
SPEC_THRESHOLDS: dict[str, tuple[str, str, float | bool, int]] = {
    # "100% exact pixel and associated metadata round-trip across >=1,000 randomized valid
    #  matrices and approved codec golden fixtures."
    "SC-101": ("exact_roundtrip_rate", "==", 1.0, 1000),
    # "100% successful conversion of declared valid WAV fixtures; rejection of all declared
    #  malformed and oversized inputs."
    "SC-102": ("fixture_outcome_rate", "==", 1.0, 1),
    # "Known tone localization within the expected STFT bin tolerance on unambiguous test tones."
    "SC-103": ("tone_localized_rate", "==", 1.0, 1),
    # "Correct dimensions and time mapping for all fixtures; decoded numerical matrix
    #  reconstructible without original WAV."
    "SC-104": ("timing_correct_rate", "==", 1.0, 1),
    # "Deterministic repeated output hashes in the pinned environment"
    "SC-105": ("deterministic_rate", "==", 1.0, 1),
    # "In-range normalized nearest-integer 8-bit intensity absolute error <=0.5/255"
    "SC-106": ("max_abs_error_normalized_in_range", "<=", 0.5 / 255, 1),
    # "Report quantization error, saturation, float vs PXR sizes, compression and speed; pass
    #  corpus-generation smoke run and codec/pipeline integration suites."
    "SC-107": ("smoke_and_integration_passed", "==", True, 0),
    # "All required deterministic tests pass; ... line coverage >=90% and branch coverage >=85%;
    #  first-party project line coverage >=85%"
    "SC-070": ("tests_failed", "==", 0, 1),
    # "Primary inference uses decoded PXR only, operates offline ..."
    "SC-071": ("offline_checks_rate", "==", 1.0, 1),
    # "Declared datasets, rights, ... frozen test manifests meet applicable requirements"
    "SC-072": ("integrity_checks_rate", "==", 1.0, 1),
    # "Appropriate baseline and ablation comparisons include quantization, storage/compression
    #  and runtime trade-offs"
    "SC-073": ("baselines_reported", "==", True, 0),
    # "p50/p95 latency, real-time factor, peak RAM and storage reported."
    "SC-074": ("resources_reported", "==", True, 0),
    # "Repeatable gate command emits JSON and Markdown/HTML ..."
    "SC-075": ("report_contract_ok", "==", True, 0),
    # "GOV-001": owner decision record accepted (FR-060)
    "GOV-001": ("owner_decision_accepted", "==", True, 0),
}

SC070_ADDITIONAL = {"core_line": 0.90, "core_branch": 0.85, "project_line": 0.85}


def test_all_phase1_criteria_present() -> None:
    gate, _ = load_gate(GATE)
    ids = [c.id for c in gate.criteria]
    expected = [f"SC-{n}" for n in range(101, 108)] + [f"SC-0{n}" for n in range(70, 77)]
    assert set(expected) | {"GOV-001"} == set(ids)
    assert gate.phase == 1 and gate.gate_id == "phase1"


@pytest.mark.parametrize("criterion_id", sorted(SPEC_THRESHOLDS))
def test_thresholds_match_spec(criterion_id: str) -> None:
    gate, _ = load_gate(GATE)
    criterion = next(c for c in gate.criteria if c.id == criterion_id)
    metric, op, threshold, min_denominator = SPEC_THRESHOLDS[criterion_id]
    assert criterion.metric == metric
    assert criterion.op == op
    assert criterion.threshold == threshold
    assert criterion.min_denominator == min_denominator
    assert criterion.requirements, "every criterion traces to requirements"


def test_sc070_coverage_thresholds() -> None:
    gate, _ = load_gate(GATE)
    sc070 = next(c for c in gate.criteria if c.id == "SC-070")
    assert {a.metric: a.threshold for a in sc070.additional} == SC070_ADDITIONAL
    assert all(a.op == ">=" for a in sc070.additional)


def test_sc074_regression_rule() -> None:
    gate, _ = load_gate(GATE)
    sc074 = next(c for c in gate.criteria if c.id == "SC-074")
    rule = {a.metric: (a.op, a.threshold) for a in sc074.additional}
    assert rule["max_regression_ratio"] == ("<=", 1.10)


def test_owner_and_reference_flags() -> None:
    gate, _ = load_gate(GATE)
    by_id = {c.id: c for c in gate.criteria}
    assert by_id["SC-076"].owner_approval is True
    assert [c.id for c in gate.criteria if c.owner_approval] == ["SC-076"]
    assert by_id["SC-101"].requires == ["reference_codec"]
    assert by_id["GOV-001"].evidence == "governance"


def test_gate_hash_tracks_file(tmp_path: Path) -> None:
    copy = tmp_path / "phase1.toml"
    shutil.copy(GATE, copy)
    _, original = load_gate(copy)
    assert original == load_gate(GATE)[1] and original.startswith("sha256:")
    copy.write_text(copy.read_text(encoding="utf-8") + "\n# edited\n", encoding="utf-8")
    assert load_gate(copy)[1] != original
