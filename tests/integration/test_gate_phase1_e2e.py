"""T118 - the real Phase 1 gate on committed fixtures (quickstart section 7)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pare.evaluation.gate import run_gate
from pare.evaluation.report_schema import EvidenceReport
from pare.pxr.reference import locate_cli

ROOT = Path(__file__).resolve().parents[2]
CODEC_ARTIFACTS = ROOT / "artifacts" / "codec"
OUT_DIRS: dict[str, Path] = {}

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def reports(tmp_path_factory: pytest.TempPathFactory) -> dict[str, EvidenceReport]:
    base = tmp_path_factory.mktemp("gate")
    out = {}
    for name, caps in (("detected", None), ("no_reference", {"reference_codec": False})):
        OUT_DIRS[name] = base / name
        out[name] = run_gate(
            1,
            gate_config=ROOT / "configs" / "gates" / "phase1.toml",
            out_dir=base / name,
            repo_root=ROOT,
            capabilities=caps,
        )
    return out


def _criterion(report: EvidenceReport, cid: str) -> object:
    return next(c for c in report.criteria if c.id == cid)


def test_conversion_criteria_have_real_denominators(reports: dict[str, EvidenceReport]) -> None:
    report = reports["detected"]
    for cid in ("SC-102", "SC-103", "SC-104", "SC-105", "SC-106"):
        c = _criterion(report, cid)
        assert c.status == "PASS", (cid, c.reason)  # type: ignore[attr-defined]
        assert (c.denominator or 0) > 0, cid  # type: ignore[attr-defined]
    sc102 = _criterion(report, "SC-102")
    assert sc102.denominator == 16 + 18  # type: ignore[attr-defined]  # valid + malformed


def test_sc101_depends_on_reference_toolchain(reports: dict[str, EvidenceReport]) -> None:
    evidence_present = (CODEC_ARTIFACTS / "differential.jsonl").is_file() and (
        CODEC_ARTIFACTS / "roundtrip.jsonl"
    ).is_file()
    detected = _criterion(reports["detected"], "SC-101")
    if locate_cli() is not None and evidence_present:
        assert detected.status == "PASS", detected.reason  # type: ignore[attr-defined]
    else:
        assert detected.status == "BLOCKED"  # type: ignore[attr-defined]
    assert _criterion(reports["no_reference"], "SC-101").status == "BLOCKED"  # type: ignore[attr-defined]


def test_sc107_and_sc071_evidence(reports: dict[str, EvidenceReport]) -> None:
    report = reports["detected"]
    sc107 = _criterion(report, "SC-107")
    if not any((ROOT / "fixtures" / "speech-smoke").glob("*")):
        assert sc107.status == "BLOCKED" and "T110" in (sc107.reason or "")  # type: ignore[attr-defined]
    else:
        assert any("speech-smoke" in e for e in sc107.evidence)  # type: ignore[attr-defined]
    sc071 = _criterion(report, "SC-071")
    assert sc071.status == "PASS", sc071.reason  # type: ignore[attr-defined]
    evidence_file = OUT_DIRS["detected"] / "evidence" / "offline_guard.json"
    details = json.loads(evidence_file.read_text(encoding="utf-8"))
    assert details["details"]["forbidden_modules_loaded"] == []
    assert len(details["details"]["files_opened"]) == 2


def test_overall_is_never_self_certified(reports: dict[str, EvidenceReport]) -> None:
    report = reports["detected"]
    assert report.awaiting_owner == ["SC-076"]
    assert _criterion(report, "GOV-001").status in ("BLOCKED", "PASS")
    assert report.status in ("FAIL", "BLOCKED")  # GOV-001 is BLOCKED until the owner accepts
    assert report.owner_approval.approved_by is None
