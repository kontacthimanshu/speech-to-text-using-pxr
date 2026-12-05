"""T033 - DSP output against analytically derived fixture expectations (SC-103)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.audio import load_wav, normalize
from pare.config.limits import Limits
from pare.features import REFERENCE_CONFIG, log_mel_db, mel_filterbank, stft_power

SIGNALS = Path(__file__).resolve().parents[2] / "fixtures" / "signals"
EXPECTED: dict[str, Any] = json.loads((SIGNALS / "expected.json").read_text(encoding="utf-8"))
FILES: dict[str, dict[str, Any]] = EXPECTED["files"]


def _pcm(name: str) -> np.ndarray:
    return normalize(load_wav(SIGNALS / name, Limits())).samples


@pytest.mark.parametrize("name", sorted(FILES))
def test_frame_count_and_padding(name: str) -> None:
    m = log_mel_db(_pcm(name), REFERENCE_CONFIG)
    assert m.db.shape == (80, FILES[name]["n_frames"])
    assert m.timing.n_frames == FILES[name]["n_frames"]
    assert m.timing.padded_samples_at_end == FILES[name]["padded_samples_at_end"]


TONES = sorted(n for n, f in FILES.items() if f.get("kind") == "tone")


@pytest.mark.parametrize("name", TONES)
def test_tone_peak_bin_and_band(name: str) -> None:
    spec = FILES[name]
    pcm = _pcm(name)
    power = stft_power(pcm, REFERENCE_CONFIG)
    middle = power.shape[0] // 2
    assert abs(int(power[middle].argmax()) - spec["expected_fft_bin"]) <= 1
    if spec["mel_band_unambiguous"]:
        db = log_mel_db(pcm, REFERENCE_CONFIG).db
        assert int(db[:, middle].argmax()) == spec["expected_mel_band"]


def test_impulse_is_broadband() -> None:
    """An impulse has a flat spectrum. With unit-peak (not area-normalised) HTK triangles, wider
    high bands collect more bins, so flatness is checked per FFT bin and per unit filter weight
    (raw Mel energy rises ~12 dB from band 0 to band 79 by construction)."""
    spec = FILES["impulse-0.5s.wav"]
    pcm = _pcm("impulse-0.5s.wav")
    frame = spec["impulse_sample"] // 160 - 1  # a frame whose window contains the impulse
    power_db = 10 * np.log10(stft_power(pcm, REFERENCE_CONFIG)[frame])
    assert power_db.max() - power_db.min() < 1e-6
    weights = mel_filterbank(REFERENCE_CONFIG).sum(axis=1)
    col = log_mel_db(pcm, REFERENCE_CONFIG).db[:, frame] - 10 * np.log10(weights)
    assert int(np.sum(col >= col.max() - 6.0)) >= 70


def test_silence_at_floor() -> None:
    db = log_mel_db(_pcm("silence-1s.wav"), REFERENCE_CONFIG).db
    assert np.all(db == pytest.approx(-100.0))


def test_sweep_peak_band_non_decreasing() -> None:
    db = log_mel_db(_pcm("sweep-100-7000hz-2s.wav"), REFERENCE_CONFIG).db
    peaks = db[:, 2:-2].argmax(axis=0)
    smoothed = np.maximum.accumulate(peaks)
    assert np.mean(peaks == smoothed) > 0.97
    assert peaks[-1] > peaks[0] + 40


def test_two_tone_has_two_separated_peaks() -> None:
    spec = FILES["two-tone-440-3000hz.wav"]
    power = stft_power(_pcm("two-tone-440-3000hz.wav"), REFERENCE_CONFIG)
    frame = power[power.shape[0] // 2]
    top = sorted(int(i) for i in np.argsort(frame)[-6:])
    for expected in spec["expected_fft_bins"]:
        assert any(abs(b - expected) <= 1 for b in top)
    db = log_mel_db(_pcm("two-tone-440-3000hz.wav"), REFERENCE_CONFIG).db[:, 50]
    low, high = spec["expected_mel_bands"]
    assert db[low] > db[(low + high) // 2] + 20
    assert db[high] > db[(low + high) // 2] + 20
