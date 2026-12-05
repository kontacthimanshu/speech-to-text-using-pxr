"""T081 - quarantine rules (contracts/corpus-manifest.md §3)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from pare.config.limits import Limits
from pare.corpus.quality import assess_wav, counted
from pare.tools.make_signal_fixtures import write_wav


def _wav(tmp_path: Path, x: np.ndarray, rate: int = 16000) -> bytes:
    path = tmp_path / "x.wav"
    write_wav(path, x, rate)
    return path.read_bytes()


def _tone(seconds: float, amp: float = 0.3) -> np.ndarray:
    t = np.arange(int(16000 * seconds)) / 16000
    return amp * np.sin(2 * np.pi * 300 * t)


def test_accepts_clean_tone(tmp_path: Path) -> None:
    result = assess_wav(_wav(tmp_path, _tone(0.5)))
    assert result.disposition == "accepted" and result.reason is None
    assert result.duration_s == pytest.approx(0.5)


@pytest.mark.parametrize(
    ("make", "reason"),
    [
        (lambda: _tone(0.05), "too_short"),
        (lambda: np.zeros(8000), "silent"),
        (lambda: _tone(0.5, amp=0.0005), "silent"),  # about -69 dBFS RMS
        (lambda: np.clip(_tone(0.5, amp=3.0), -1, 1), "clipped"),
    ],
)
def test_quarantine_reasons(tmp_path: Path, make: object, reason: str) -> None:
    result = assess_wav(_wav(tmp_path, make()))  # type: ignore[operator]
    assert result.disposition == f"quarantined:{reason}"


def test_too_long_and_refused(tmp_path: Path) -> None:
    result = assess_wav(_wav(tmp_path, _tone(2.0)), Limits(max_duration_s=1.0))
    assert result.disposition == "quarantined:too_long"
    assert assess_wav(b"not a wav").disposition == "quarantined:audio_refused"


def test_provider_error_and_augmentation_duration(tmp_path: Path) -> None:
    assert assess_wav(b"", provider_error="E-X").disposition == "quarantined:provider_error"
    wav = _wav(tmp_path, _tone(0.5))
    ok = assess_wav(wav, expected_duration_s=0.5, duration_tolerance_s=0.01)
    bad = assess_wav(wav, expected_duration_s=0.6, duration_tolerance_s=0.01)
    assert ok.disposition == "accepted"
    assert bad.disposition == "quarantined:augmentation_duration"


def test_quarantined_excluded_from_counts() -> None:
    class S:
        def __init__(self, d: str) -> None:
            self.quality_disposition = d

    samples = [S("accepted"), S("quarantined:silent"), S("accepted"), S("invalid")]
    assert len(counted(samples)) == 2
