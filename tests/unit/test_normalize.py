"""T030 - reference normalisation rules (research R-004)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
from scipy.signal import resample_poly

from pare.audio import REFERENCE_RULES, load_wav, normalize
from pare.config.limits import Limits
from pare.tools.make_signal_fixtures import write_wav

SIGNALS = Path(__file__).resolve().parents[2] / "fixtures" / "signals"


def test_stereo_44k1_downmix_mean_then_resample_kaiser5() -> None:
    raw = load_wav(SIGNALS / "sweep-stereo-44k1.wav", Limits())
    norm = normalize(raw)
    mono = raw.samples.mean(axis=1)
    expected = resample_poly(mono, 160, 441, window=("kaiser", 5.0))
    np.testing.assert_array_equal(norm.samples, expected)
    assert norm.sample_rate_hz == 16000
    assert (norm.rules["up"], norm.rules["down"]) == (160, 441)
    assert norm.rules["downmix"] == "mean"
    assert norm.rules["resampler"] == "resample_poly/kaiser5.0"
    assert norm.original_duration_s == Decimal(raw.info.frame_count) / Decimal(44100)


def test_16k_mono_unchanged_bit_for_bit() -> None:
    raw = load_wav(SIGNALS / "tone-1000hz-1s.wav", Limits())
    norm = normalize(raw)
    np.testing.assert_array_equal(norm.samples, raw.samples[:, 0])
    data = (SIGNALS / "tone-1000hz-1s.wav").read_bytes()
    assert norm.pcm16 == data[-32000:]  # canonical PCM equals the original 16-bit payload
    assert norm.rules["up"] == norm.rules["down"] == 1


def test_8k_upsample_factors_reduced_by_gcd() -> None:
    norm = normalize(load_wav(SIGNALS / "tone-1000hz-8k.wav", Limits()))
    assert (norm.rules["up"], norm.rules["down"]) == (2, 1)
    assert norm.samples.size == 16000


def test_pcm16_round_half_even_and_saturation(tmp_path: Path) -> None:
    # canonical PCM16 = clip(round_half_even(x * 32768), -32768, 32767); k/65536 are exact halves
    values = np.array([1, 3, 5], dtype=float) / 65536
    samples = np.concatenate([values, [1.0, -1.0, 0.0, 1.2, -1.3]])
    path = tmp_path / "f.wav"
    write_wav(path, samples, 16000, bits=64, fmt="float")
    norm = normalize(load_wav(path, Limits()))
    pcm = np.frombuffer(norm.pcm16, dtype="<i2")
    assert pcm[:3].tolist() == [0, 2, 2]
    assert pcm[3:].tolist() == [32767, -32768, 0, 32767, -32768]
    assert norm.saturated_samples == 3
    assert norm.pcm16_sha256.startswith("sha256:")


@pytest.mark.parametrize(
    ("signal", "flag"),
    [
        (np.zeros(1600), "silent"),
        (np.clip(2.0 * np.sin(np.arange(1600) / 5), -1, 1), "clipped"),
        (1e-4 * np.sin(np.arange(1600) / 5), "low_amplitude"),
        (0.3 + 0.1 * np.sin(np.arange(1600) / 5), "dc_offset"),
    ],
)
def test_quality_flags_informational(tmp_path: Path, signal: np.ndarray, flag: str) -> None:
    path = tmp_path / "q.wav"
    write_wav(path, signal, 16000, bits=32, fmt="float")
    norm = normalize(load_wav(path, Limits()))
    assert flag in norm.quality_flags
    assert norm.samples.size == 1600  # never blocks


def test_reference_rules_are_documented_constants() -> None:
    assert REFERENCE_RULES.downmix == "mean"
    assert REFERENCE_RULES.target_rate_hz == 16000
    assert REFERENCE_RULES.kaiser_beta == 5.0
    assert (REFERENCE_RULES.gain, REFERENCE_RULES.dc, REFERENCE_RULES.trim) == ("none",) * 3
