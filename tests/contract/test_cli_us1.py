"""T049 - US1 CLI verbs, JSON shapes and exit codes (contracts/cli.md)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.cli.main import main

ROOT = Path(__file__).resolve().parents[2]
SIGNALS = ROOT / "fixtures" / "signals"
MALFORMED = ROOT / "fixtures" / "wav-malformed"


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    code = main(["--json", *argv])
    out = capsys.readouterr().out.strip()
    assert out.count("\n") == 0, out  # exactly one JSON object
    return code, json.loads(out)


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "pare.toml").write_text('[paths]\ndata_root = "data"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_audio_validate(capsys: pytest.CaptureFixture[str], project: Path) -> None:
    code, payload = run(
        capsys, "audio", "validate", str(SIGNALS / "tone-500hz-1s.wav"), str(MALFORMED / "alaw.wav")
    )
    assert code == 2
    results = {Path(r["path"]).name: r for r in payload["results"]}
    assert results["tone-500hz-1s.wav"]["status"] == "ok"
    assert results["tone-500hz-1s.wav"]["sample_rate_hz"] == 16000
    assert results["alaw.wav"]["status"] == "refused"
    assert results["alaw.wav"]["refusal"]["code"] == "E-AUDIO-UNSUPPORTED-FORMAT"
    code, payload = run(capsys, "audio", "validate", str(SIGNALS / "tone-500hz-1s.wav"))
    assert code == 0 and payload["status"] == "ok"


def test_convert_and_refuse_existing(capsys: pytest.CaptureFixture[str], project: Path) -> None:
    out = project / "out"
    code, payload = run(
        capsys, "convert", str(SIGNALS / "tone-500hz-1s.wav"), "--out-dir", str(out)
    )
    assert code == 0 and payload["status"] == "ok"
    rec = payload["record"]
    assert rec["status"] == "succeeded" and rec["pxr_sha256"].startswith("sha256:")
    code, payload = run(
        capsys, "convert", str(SIGNALS / "tone-500hz-1s.wav"), "--out-dir", str(out)
    )
    assert code == 2 or code == 4
    assert payload["status"] in {"refused", "error"}
    assert payload["refusal"]["code"] == "E-OUTPUT-EXISTS"
    code, _ = run(
        capsys, "convert", str(SIGNALS / "tone-500hz-1s.wav"), "--out-dir", str(out), "--force"
    )
    assert code == 0


def test_convert_refusal_exit_2(capsys: pytest.CaptureFixture[str], project: Path) -> None:
    code, payload = run(
        capsys, "convert", str(MALFORMED / "empty.wav"), "--out-dir", str(project / "o")
    )
    assert code == 2
    assert payload == {"status": "refused", "refusal": payload["refusal"]}
    assert set(payload["refusal"]) >= {"code", "message", "field", "found", "required"}


def test_convert_batch(capsys: pytest.CaptureFixture[str], project: Path) -> None:
    src = project / "in"
    src.mkdir()
    for name in ("tone-250hz-1s.wav", "tone-500hz-1s.wav"):
        shutil.copy(SIGNALS / name, src / name)
    code, payload = run(
        capsys, "convert-batch", str(src), "--out-dir", str(project / "o"), "--jobs", "2"
    )
    assert code == 0
    assert [Path(i["path"]).name for i in payload["items"]] == [
        "tone-250hz-1s.wav",
        "tone-500hz-1s.wav",
    ]
    assert Path(payload["report"]).is_file()
    code, _ = run(
        capsys, "convert-batch", str(src), "--out-dir", str(project / "o2"), "--jobs", "9"
    )
    assert code == 4


def test_pxr_decode_and_inspect(capsys: pytest.CaptureFixture[str], project: Path) -> None:
    out = project / "out"
    run(capsys, "convert", str(SIGNALS / "two-tone-440-3000hz.wav"), "--out-dir", str(out))
    pxr = out / "two-tone-440-3000hz.pxr"
    npz = project / "m.npz"
    code, payload = run(capsys, "pxr", "decode", str(pxr), "--out-npz", str(npz))
    assert code == 0
    opened = {Path(p).name for p in payload["files_opened"]}
    assert opened == {"two-tone-440-3000hz.pxr", "two-tone-440-3000hz.pxr.meta.json"}
    assert payload["width"] == 99 and payload["height"] == 80
    assert payload["n_frames"] == 99 and not payload["timing_unknown"]
    assert payload["codec_backend"] in ("native", "reference")
    assert payload["reference_conformance"] in ("verified", "unverified", "blocked")
    with np.load(npz) as arrays:
        assert set(arrays.files) == {"gray", "db", "frame_start_s"}
        assert arrays["gray"].dtype == np.uint8 and arrays["db"].dtype == np.float32
        assert arrays["frame_start_s"].dtype == np.float64
    code, payload = run(capsys, "pxr", "inspect", str(pxr))
    assert code == 0
    assert payload["width"] == 99 and payload["height"] == 80
    assert payload["reference_conformance"] in {"verified", "unverified", "blocked"}
    assert sum(payload["histogram"]) == 99 * 80
    assert "quantization" in payload and "timing" in payload


def test_pxr_decode_refuses_malformed(capsys: pytest.CaptureFixture[str], project: Path) -> None:
    code, payload = run(
        capsys, "pxr", "decode", str(ROOT / "fixtures" / "pxr-malformed" / "r07-lowercase-hex.pxr")
    )
    assert code == 2
    assert payload["refusal"]["code"] == "E-PXR-SYNTAX"
    assert payload["refusal"]["rule"] == "R-07"


def test_viz_help_lists_kinds(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["viz", "--help"]) == 0
    text = capsys.readouterr().out
    for word in ("--out", "--kind", "waveform", "logmel", "pxr", "all"):
        assert word in text
