"""T072 - the Phase 2 gate end to end on the FIXTURE corpus (tests/gate/fixtures/phase2/).

Phase 1 evidence is synthesised from the gate definition (every Phase 1 check met) so the test
exercises the Phase 2 pipeline and collectors for real; a forced Phase 1 regression must FAIL the
Phase 2 gate. The fixture gate's reduced denominators are not evidence.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from pare.evaluation.collectors.base import Evidence, MetricValue
from pare.evaluation.gate import exit_code, run_gate
from pare.evaluation.report_schema import EvidenceReport, load_gate

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "tests" / "gate" / "fixtures" / "phase2" / "gate.toml"
PHASE2_COLLECTORS = {
    "recognition_accuracy",
    "rejection",
    "robustness",
    "representation_comparison",
    "dictionary_reproducibility",
    "recognition_trace",
    "recognition_latency",
}

pytestmark = pytest.mark.slow


def _satisfying(op: str, threshold: Any) -> Any:
    if isinstance(threshold, bool):
        return threshold
    return {"==": threshold, ">=": threshold, "<=": threshold}.get(
        op, threshold + 1 if op == ">" else threshold - 1
    )


def synthetic_phase1_evidence(out: Path) -> Path:
    """Evidence for every non-Phase-2 collector the gate names, meeting every check."""
    gate, _ = load_gate(GATE, ROOT)
    evidence: dict[str, dict[str, MetricValue]] = {}
    for c in gate.criteria:
        if c.owner_approval or c.evidence in PHASE2_COLLECTORS:
            continue
        for chk in c.checks():
            den = max(chk.min_denominator, 1)
            observed = _satisfying(chk.op, chk.threshold)
            num = round(observed * den) if isinstance(observed, float) and observed <= 1 else None
            evidence.setdefault(c.evidence, {})[chk.metric] = MetricValue(
                observed=observed, numerator=num, denominator=den
            )
    out.mkdir(parents=True, exist_ok=True)
    for name, metrics in evidence.items():
        ev = Evidence(collector=name, status="ok", metrics=metrics, evidence=["synthetic"])
        (out / f"{name}.json").write_text(ev.model_dump_json(), encoding="utf-8")
    return out


@pytest.fixture(scope="module")
def gate_run(tmp_path_factory: pytest.TempPathFactory) -> tuple[EvidenceReport, Path]:
    base = tmp_path_factory.mktemp("phase2-gate")
    report = run_gate(
        2,
        gate_config=GATE,
        out_dir=base / "out",
        repo_root=ROOT,
        evidence_dir=synthetic_phase1_evidence(base / "phase1"),
        collect_missing=True,
        capabilities={"reference_codec": True},
    )
    return report, base


def test_fixture_gate_status_follows_the_measured_criteria(gate_run: Any) -> None:
    """The fixture is tiny: 2 test trials per voice and word (coverage needs 3) and its rule
    misses the fitting target, so SC-201-synthetic and SC-203 FAIL honestly; the human cohort
    does not exist, so SC-201-human is BLOCKED and names what is missing."""
    report, _ = gate_run
    by_id = {c.id: c for c in report.criteria}
    assert report.status == "FAIL" and exit_code(report) == 10
    assert by_id["SC-201-synthetic"].status == "FAIL"
    assert "synthetic_voices_covering" in (by_id["SC-201-synthetic"].reason or "")
    assert by_id["SC-203"].status == "FAIL"
    assert "invocab_false_rejection_synthetic" in (by_id["SC-203"].reason or "")
    assert by_id["SC-201-human"].status == "BLOCKED"
    assert "0 of 3 speakers" in (by_id["SC-201-human"].reason or "")
    assert by_id["SC-206"].status == "INFO"
    assert by_id["SC-076"].status == "PENDING_OWNER"
    for cid in ("SC-204", "SC-205", "SC-207", "SC-208", "SC-073", "SC-074"):
        assert by_id[cid].status == "PASS", (cid, by_id[cid].reason)


def test_evidence_files_written(gate_run: Any) -> None:
    _, base = gate_run
    out = base / "out"
    for name in (
        "gate-report.json",
        "gate-report.md",
        "confusion-synthetic.csv",
        "confusion-human.csv",
        "per-speaker.csv",
        "tradeoff-validation.csv",
        "representation-comparison.md",
        "dictionary-reproducibility.json",
        "recognition-trace.jsonl",
    ):
        assert (out / name).is_file(), name
    doc = json.loads((out / "gate-report.json").read_text(encoding="utf-8"))
    assert doc["gate_id"] == "phase2-fixture"


def _patch(path: Path, metric: str, **values: Any) -> None:
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["metrics"][metric].update(values)
    path.write_text(json.dumps(doc), encoding="utf-8")


def test_blocked_then_forced_phase1_regression_fails(gate_run: Any) -> None:
    """With the two fixture shortfalls patched to pass, the gate is BLOCKED (human cohort,
    exit 11); a Phase 1 regression on top of that makes the Phase 2 gate FAIL (exit 10)."""
    _, base = gate_run
    evidence = base / "patched"
    shutil.copytree(base / "out" / "evidence", evidence)
    _patch(evidence / "recognition_accuracy.json", "synthetic_voices_covering", observed=5)
    _patch(
        evidence / "rejection.json", "invocab_false_rejection_synthetic", observed=0.0, numerator=0
    )
    report = run_gate(
        2,
        gate_config=GATE,
        out_dir=base / "out2",
        repo_root=ROOT,
        evidence_dir=evidence,
        capabilities={"reference_codec": True},
    )
    assert report.status == "BLOCKED" and exit_code(report) == 11
    _patch(
        evidence / "codec_conformance.json", "exact_roundtrip_rate", observed=0.999, numerator=999
    )
    report = run_gate(
        2,
        gate_config=GATE,
        out_dir=base / "out3",
        repo_root=ROOT,
        evidence_dir=evidence,
        capabilities={"reference_codec": True},
    )
    assert report.status == "FAIL" and exit_code(report) == 10
    assert [f["id"] for f in report.failures] == ["SC-101"]
