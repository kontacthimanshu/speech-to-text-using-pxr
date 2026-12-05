"""T113 - the evidence report validates against its exported JSON Schema; Markdown is derived."""

from __future__ import annotations

import json
import re
from pathlib import Path

import jsonschema
import pytest

from pare.evaluation.gate import run_gate
from pare.evaluation.render_md import render_markdown
from pare.evaluation.report_schema import EvidenceReport, export_schema

FIXTURES = Path(__file__).with_name("fixtures")
SCHEMA_FILE = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "pare"
    / "evaluation"
    / "schemas"
    / "gate-report.schema.json"
)
NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?:e-?\d+)?")


@pytest.fixture
def report(tmp_path: Path) -> EvidenceReport:
    return run_gate(
        1,
        gate_config=FIXTURES / "gate.toml",
        out_dir=tmp_path / "out",
        evidence_dir=FIXTURES / "fail",
        capabilities={},
    )


def test_committed_schema_is_current() -> None:
    assert json.loads(SCHEMA_FILE.read_text(encoding="utf-8")) == export_schema()


def test_report_validates(report: EvidenceReport, tmp_path: Path) -> None:
    data = json.loads((tmp_path / "out" / "gate-report.json").read_text(encoding="utf-8"))
    jsonschema.validate(data, export_schema())
    assert data["owner_approval"] == {"approved_by": None, "date": None, "decision": None}
    assert data["gate_sha256"].startswith("sha256:")
    assert {"revision", "environment", "manifests", "feature_config"} <= set(data)
    assert data["environment"]["env_fingerprint_id"].startswith("sha256:")
    assert data["feature_config"]["sha256"].startswith("sha256:")
    assert data["status"] == "FAIL" and data["awaiting_owner"] == ["X-OWNER"]


def test_owner_approval_cannot_be_filled(report: EvidenceReport) -> None:
    data = report.model_dump(mode="json")
    data["owner_approval"]["approved_by"] = "someone"
    with pytest.raises(ValueError):
        EvidenceReport.model_validate(data)


def test_inconsistent_status_rejected(report: EvidenceReport) -> None:
    data = report.model_dump(mode="json")
    data["status"] = "PASS"
    with pytest.raises(ValueError):
        EvidenceReport.model_validate(data)


def test_markdown_numbers_come_from_json(report: EvidenceReport, tmp_path: Path) -> None:
    md = (tmp_path / "out" / "gate-report.md").read_text(encoding="utf-8")
    assert md == render_markdown(report)
    json_text = (tmp_path / "out" / "gate-report.json").read_text(encoding="utf-8")
    json_numbers = set(NUMBER.findall(json_text))
    missing = sorted(set(NUMBER.findall(md)) - json_numbers)
    assert not missing, missing
    assert "## Known weaknesses / unfavourable results" in md
    for criterion in report.criteria:
        assert f"| {criterion.id} |" in md
    assert "gate_sha256" in md and report.gate_sha256 in md
