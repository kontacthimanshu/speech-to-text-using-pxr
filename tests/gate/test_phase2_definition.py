"""T070 - configs/gates/phase2.toml carries the master thresholds verbatim and includes Phase 1."""

from __future__ import annotations

from pathlib import Path

from pare.evaluation.report_schema import GateCriterion, load_gate

ROOT = Path(__file__).resolve().parents[2]
PHASE2 = ROOT / "configs" / "gates" / "phase2.toml"
PHASE1 = ROOT / "configs" / "gates" / "phase1.toml"


def _criteria() -> dict[str, GateCriterion]:
    gate, _ = load_gate(PHASE2, ROOT)
    return {c.id: c for c in gate.criteria}


def _check(c: GateCriterion, metric: str) -> tuple[str, float, int]:
    for chk in c.checks():
        if chk.metric == metric:
            return chk.op, float(chk.threshold), chk.min_denominator
    raise AssertionError(f"{c.id} has no check {metric}")


def test_master_thresholds_exactly() -> None:
    c = _criteria()
    assert _check(c["SC-201-synthetic"], "top1_synthetic") == (">=", 0.95, 750)
    assert _check(c["SC-201-synthetic"], "synthetic_voices_covering")[:2] == (">=", 5.0)
    assert _check(c["SC-201-human"], "top1_human_cohort") == (">=", 0.95, 450)
    assert _check(c["SC-202"], "top3_synthetic") == (">=", 0.98, 750)
    assert _check(c["SC-202"], "top3_human_cohort") == (">=", 0.98, 450)
    assert _check(c["SC-203"], "unknown_rejection_synthetic") == (">=", 0.90, 200)
    assert _check(c["SC-203"], "unknown_rejection_human") == (">=", 0.90, 200)
    assert _check(c["SC-203"], "invocab_false_rejection_synthetic")[:2] == ("<=", 0.05)
    assert _check(c["SC-203"], "invocab_false_rejection_human")[:2] == ("<=", 0.05)
    assert _check(c["SC-206"], "latency_ms_p95")[:2] == ("<=", 2000.0)
    assert _check(c["SC-207"], "recognition_repeat_identical_rate") == ("==", 1.0, 20)
    assert _check(c["SC-208"], "formal_results_trace_clean_rate")[:2] == ("==", 1.0)


def test_phase1_is_included_and_extended() -> None:
    phase1, _ = load_gate(PHASE1, ROOT)
    c = _criteria()
    assert {x.id for x in phase1.criteria} <= set(c)
    assert "representations_compared" in [k.metric for k in c["SC-073"].checks()]
    assert "max_recognition_regression_ratio" in [k.metric for k in c["SC-074"].checks()]
    assert c["SC-076"].owner_approval


def test_non_gating_criteria() -> None:
    c = _criteria()
    assert not c["SC-206"].gating
    assert not c["FR-224-unseen-voices"].gating and not c["SC-201-supplementary"].gating
    gating = [x for x in c.values() if x.gating and not x.owner_approval]
    assert {
        "SC-201-synthetic",
        "SC-201-human",
        "SC-202",
        "SC-203",
        "SC-204",
        "SC-205",
        "SC-207",
        "SC-208",
    } <= {x.id for x in gating}


def test_fixture_gate_differs_only_in_denominators() -> None:
    formal = _criteria()
    fixture, _ = load_gate(ROOT / "tests" / "gate" / "fixtures" / "phase2" / "gate.toml", ROOT)
    assert fixture.gate_id == "phase2-fixture"
    for c in fixture.criteria:
        f = formal[c.id]
        assert [(k.metric, k.op) for k in c.checks()] == [(k.metric, k.op) for k in f.checks()]
        for a, b in zip(c.checks(), f.checks(), strict=True):
            if a.metric != "synthetic_voices_covering":
                assert a.threshold == b.threshold, (c.id, a.metric)


def test_gate_hash_covers_included_file(tmp_path: Path) -> None:
    _, h1 = load_gate(PHASE2, ROOT)
    root = tmp_path
    (root / "configs" / "gates").mkdir(parents=True)
    (root / "configs" / "gates" / "phase2.toml").write_bytes(PHASE2.read_bytes())
    (root / "configs" / "gates" / "phase1.toml").write_bytes(PHASE1.read_bytes() + b"\n# x\n")
    _, h2 = load_gate(root / "configs" / "gates" / "phase2.toml", root)
    assert h1 != h2
