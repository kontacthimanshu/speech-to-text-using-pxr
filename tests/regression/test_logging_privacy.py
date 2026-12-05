"""T128 - DEBUG logs never carry sample arrays, human transcripts, absolute paths or environment
variable values (NFR-006, FR-020)."""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.audio.encode import pcm16_wav_bytes
from pare.cli.main import main
from pare.cli.output import RedactingFilter

ROOT = Path(__file__).resolve().parents[2]
TRANSCRIPT = "quietly orbiting marmalade"  # distinctive human-speech transcript
ENV_SECRET = "env-value-must-not-be-logged-7f3a"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "pare.toml").write_text(
        '[paths]\ndata_root = "data"\ncache_root = "data/cache"\n', encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PARE_PRIVACY_PROBE", ENV_SECRET)
    return tmp_path


def _human_source(root: Path) -> Path:
    src = root / "human"
    src.mkdir()
    tone = 0.3 * np.sin(2 * np.pi * 300 * np.arange(8000) / 16000)
    (src / "clip.wav").write_bytes(pcm16_wav_bytes(tone, 16000))
    row = {"path": "clip.wav", "text": TRANSCRIPT, "speaker": "volunteer-17"}
    (src / "labels.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    return src


def test_debug_logs_are_private(
    project: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
    small_manifest_raw: Any,
) -> None:
    caplog.set_level(logging.DEBUG)
    wav = project / "tone.wav"
    shutil.copy(ROOT / "fixtures" / "signals" / "tone-1000hz-1s.wav", wav)
    manifest = project / "small.manifest.json"
    manifest.write_text(json.dumps(small_manifest_raw()), encoding="utf-8")
    source = _human_source(project)
    rights = ROOT / "configs" / "rights" / "speech-commands.toml"
    runs = [
        ["--log-level", "debug", "convert", str(wav), "--out-dir", "out"],
        ["--log-level", "debug", "corpus", "import", str(source), "--rights", str(rights)],
        ["--log-level", "debug", "corpus", "generate", str(manifest), "--provider", "fake"],
    ]
    for argv in runs:
        assert main(argv) == 0, argv
    logged = caplog.text + capsys.readouterr().err
    assert caplog.records, "DEBUG logging should capture at least one record"
    assert TRANSCRIPT not in logged
    assert "volunteer-17" not in logged
    assert ENV_SECRET not in logged
    assert str(project) not in logged and str(project.resolve()) not in logged
    assert "array(" not in logged and "[0." not in logged


def test_arrays_are_summarised_by_the_filter() -> None:
    record = logging.LogRecord("pare", logging.DEBUG, __file__, 1, "x=%s", (np.ones(5),), None)
    RedactingFilter().filter(record)
    assert record.getMessage() == "x=<array shape=(5,) dtype=float64>"
