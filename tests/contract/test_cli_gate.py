"""T116 - `pare gate run` exit codes/report files and `pare bench phase1` outputs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pare.cli.main import main

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "gate" / "fixtures"


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    code = main(["--json", *argv])
    out = capsys.readouterr().out.strip()
    assert out.count("\n") == 0, out
    return code, json.loads(out)


@pytest.mark.parametrize(
    ("bundle", "code", "status"),
    [
        ("pass", 0, "PASS"),
        ("fail", 10, "FAIL"),
        ("blocked", 11, "BLOCKED"),
        ("undercount", 10, "FAIL"),
    ],
)
def test_gate_exit_codes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, bundle: str, code: int, status: str
) -> None:
    out = tmp_path / "gate"
    got, payload = run(
        capsys,
        "gate",
        "run",
        "--phase",
        "1",
        "--gate-config",
        str(FIXTURES / "gate.toml"),
        "--evidence",
        str(FIXTURES / bundle),
        "--out-dir",
        str(out),
    )
    assert got == code
    assert payload["gate_status"] == status
    assert payload["awaiting_owner"] == ["X-OWNER"]
    assert (out / "gate-report.json").is_file() and (out / "gate-report.md").is_file()
    report = json.loads((out / "gate-report.json").read_text(encoding="utf-8"))
    assert report["status"] == status


def test_gate_refuses_unknown_phase(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    code, payload = run(capsys, "gate", "run", "--phase", "9", "--out-dir", str(tmp_path / "g"))
    assert code == 4 and payload["refusal"]["code"] == "E-GATE-CONFIG"


def test_bench_phase1(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    out = tmp_path / "bench"
    code, payload = run(
        capsys,
        "bench",
        "phase1",
        "--inputs",
        str(ROOT / "fixtures" / "signals" / "tone-1000hz-1s.wav"),
        str(ROOT / "fixtures" / "signals" / "silence-1s.wav"),
        "--repeat",
        "2",
        "--out-dir",
        str(out),
    )
    assert code == 0
    result = json.loads((out / "bench-phase1.json").read_text(encoding="utf-8"))
    for key in ("latency_ms_p50", "latency_ms_p95", "rtf_p50", "rtf_p95", "peak_rss_bytes"):
        assert result["summary"][key] > 0
    assert {"wav_bytes", "pxr_bytes", "float32_npy_bytes"} <= set(result["summary"]["sizes"])
    assert result["runs"] == 4
    md = (out / "bench-phase1.md").read_text(encoding="utf-8")
    assert "p95" in md and "RTF" in md
    assert payload["summary"]["latency_ms_p95"] == result["summary"]["latency_ms_p95"]
    # A custom workload is never compared with the baseline, which times the default workload.
    assert result["regression"]["passed"] is None
    assert "not comparable" in result["regression"]["reason"]


def test_bench_default_workload_is_compared(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    baseline = tmp_path / "baseline.toml"
    baseline.write_text(
        '[baseline]\nlatency_ms_p95 = 1e9\npeak_rss_bytes = 1e15\nenv_fingerprint_id = "x"\n'
        '[accepted]\napproved_by = "test"\ndate = "2026-12-05"\n',
        encoding="utf-8",
    )
    out = tmp_path / "bench"
    code, _ = run(capsys, "bench", "phase1", "--baseline", str(baseline), "--out-dir", str(out))
    result = json.loads((out / "bench-phase1.json").read_text(encoding="utf-8"))
    assert code == 0 and result["regression"]["passed"] is True
