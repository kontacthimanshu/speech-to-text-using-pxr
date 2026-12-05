"""T031 - STFT power spectrum (research R-005), checked against scipy as an independent oracle."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.signal import get_window, stft

from pare.features import REFERENCE_CONFIG, frame_count, hann_periodic, stft_power

CFG = REFERENCE_CONFIG


def test_periodic_hann_matches_scipy() -> None:
    # independent formulas agree to the last few ulps (not bit-for-bit)
    np.testing.assert_allclose(
        hann_periodic(400), get_window("hann", 400, fftbins=True), rtol=0, atol=1e-15
    )


@pytest.mark.parametrize(
    ("n", "frames", "pad"),
    [
        (1, 1, 399),
        (399, 1, 1),
        (400, 1, 0),
        (401, 2, 159),
        (560, 2, 0),
        (561, 3, 159),
        (16000, 99, 80),
    ],
)
def test_frame_count_and_padding(n: int, frames: int, pad: int) -> None:
    assert frame_count(n, CFG) == (frames, pad)
    assert frames == (1 if n <= 400 else 1 + math.ceil((n - 400) / 160))


def test_power_equals_scipy_stft_rescaled() -> None:
    rng = np.random.Generator(np.random.PCG64(7))
    x = rng.uniform(-0.5, 0.5, 4000)
    power = stft_power(x, CFG)
    t, pad = frame_count(x.size, CFG)
    padded = np.concatenate([x, np.zeros(pad)])
    w = get_window("hann", 400, fftbins=True)
    _, _, z = stft(
        padded,
        window=w,
        nperseg=400,
        noverlap=240,
        nfft=512,
        boundary=None,
        padded=False,
        detrend=False,
        return_onesided=True,
        scaling="spectrum",
    )
    # scaling="spectrum" divides X by sum(w); so |Z|^2 == |X|^2 / (sum w)^2
    expected = (np.abs(z) ** 2).T[:t]
    assert power.shape == (t, 257)
    np.testing.assert_allclose(power, expected, rtol=1e-9, atol=1e-20)


def test_full_scale_on_bin_sine_peaks_at_minus_6_02_db() -> None:
    f = 32 * 31.25
    x = np.sin(2 * np.pi * f * np.arange(16000) / 16000)
    power = stft_power(x, CFG)
    peak_db = 10 * np.log10(power[10].max())
    assert int(power[10].argmax()) == 32
    assert peak_db == pytest.approx(-6.0206, abs=0.01)


def test_parseval_per_frame() -> None:
    rng = np.random.Generator(np.random.PCG64(3))
    x = rng.normal(size=400)
    power = stft_power(x, CFG)[0]
    w = hann_periodic(400)
    spectrum = np.abs(np.fft.rfft(x * w, 512)) ** 2
    two_sided = spectrum[0] + 2 * spectrum[1:-1].sum() + spectrum[-1]
    energy = float(np.sum((x * w) ** 2))
    assert two_sided / 512 == pytest.approx(energy, rel=1e-9)
    np.testing.assert_allclose(power * w.sum() ** 2, spectrum, rtol=1e-12)
