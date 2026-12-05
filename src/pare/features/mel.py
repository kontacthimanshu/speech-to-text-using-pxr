"""HTK Mel filterbank with unit-peak triangles (research R-005)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

if TYPE_CHECKING:
    from pare.features.config import AcousticFeatureConfig


def hz_to_mel(f: float) -> float:
    return float(2595.0 * np.log10(1.0 + f / 700.0))


def mel_to_hz(m: float) -> float:
    return float(700.0 * (10.0 ** (m / 2595.0) - 1.0))


def mel_filterbank(cfg: AcousticFeatureConfig) -> NDArray[np.float64]:
    """Triangular filters of shape ``(n_mels, n_fft // 2 + 1)`` with peak 1 at each centre."""
    lo, hi = hz_to_mel(cfg.f_min_hz), hz_to_mel(cfg.f_max_hz)
    edges = np.array(
        [mel_to_hz(lo + (hi - lo) * i / (cfg.n_mels + 1)) for i in range(cfg.n_mels + 2)]
    )
    freqs = np.arange(cfg.n_fft // 2 + 1) * cfg.sample_rate_hz / cfg.n_fft
    left, centre, right = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    rising = (freqs[None, :] - left) / (centre - left)
    falling = (right - freqs[None, :]) / (right - centre)
    bank: NDArray[np.float64] = np.maximum(0.0, np.minimum(rising, falling))
    return bank
