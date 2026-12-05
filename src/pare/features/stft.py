"""Non-centred STFT power spectrum (research R-005)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

if TYPE_CHECKING:
    from pare.features.config import AcousticFeatureConfig


def hann_periodic(n: int) -> NDArray[np.float64]:
    """Periodic Hann window ``0.5 - 0.5 cos(2 pi k / n)``, k = 0..n-1."""
    k = np.arange(n, dtype=np.float64)
    return np.asarray(0.5 - 0.5 * np.cos(2.0 * np.pi * k / n), dtype=np.float64)


def frame_count(n_samples: int, cfg: AcousticFeatureConfig) -> tuple[int, int]:
    """``(T, padded_samples_at_end)``: T = 1 if N <= win else 1 + ceil((N - win) / hop)."""
    win, hop = cfg.win_length, cfg.hop_length
    frames = 1 if n_samples <= win else 1 + -(-(n_samples - win) // hop)
    padded = win + (frames - 1) * hop - n_samples
    return frames, padded


def stft_power(pcm: NDArray[np.float64], cfg: AcousticFeatureConfig) -> NDArray[np.float64]:
    """Power spectrum ``|X|^2 / (sum w)^2`` with shape ``(T, n_fft // 2 + 1)``."""
    x = np.asarray(pcm, dtype=np.float64)
    frames, padded = frame_count(x.size, cfg)
    if padded:
        x = np.concatenate([x, np.zeros(padded)])
    win = hann_periodic(cfg.win_length)
    index = np.arange(cfg.win_length)[None, :] + cfg.hop_length * np.arange(frames)[:, None]
    spectrum = np.fft.rfft(x[index] * win, n=cfg.n_fft, axis=1)
    power: NDArray[np.float64] = (spectrum.real**2 + spectrum.imag**2) / float(win.sum()) ** 2
    return power
