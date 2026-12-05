"""Log-Mel features and the timing map that keeps frames tied to seconds (research R-005)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from pare.features.mel import mel_filterbank
from pare.features.stft import frame_count, stft_power

if TYPE_CHECKING:
    from pare.features.config import AcousticFeatureConfig


@dataclass(frozen=True)
class TimingMap:
    """Frame index -> seconds; ``original_duration_s`` is authoritative and not derivable from T."""

    sample_rate_hz: int
    hop_length: int
    win_length: int
    n_frames: int
    original_duration_s: Decimal
    padded_samples_at_end: int
    time_origin_s: Decimal = Decimal(0)

    def frame_start_s(self, t: int) -> float:
        return self.hop_length * t / self.sample_rate_hz

    def frame_center_s(self, t: int) -> float:
        return (self.hop_length * t + self.win_length / 2) / self.sample_rate_hz

    def frame_starts(self) -> NDArray[np.float64]:
        return np.asarray(
            self.hop_length * np.arange(self.n_frames) / self.sample_rate_hz, dtype=np.float64
        )

    def frame_centers(self) -> NDArray[np.float64]:
        t = np.arange(self.n_frames)
        return np.asarray(
            (self.hop_length * t + self.win_length / 2) / self.sample_rate_hz, dtype=np.float64
        )


@dataclass(frozen=True)
class FloatLogMel:
    """Full-precision log-Mel dB, shape ``(n_mels, n_frames)``, row ``m`` = Mel band ``m``."""

    db: NDArray[np.float64]
    timing: TimingMap
    feature_config_id: str


@lru_cache(maxsize=8)
def _bank(cfg: AcousticFeatureConfig) -> NDArray[np.float64]:
    return mel_filterbank(cfg)


def log_mel_db(
    pcm: NDArray[np.float64],
    cfg: AcousticFeatureConfig,
    *,
    original_duration_s: Decimal | None = None,
) -> FloatLogMel:
    """``10 log10(max(P_mel, floor))`` per frame and Mel band."""
    x = np.asarray(pcm, dtype=np.float64)
    power = stft_power(x, cfg)
    mel = _bank(cfg) @ power.T
    db = 10.0 * np.log10(np.maximum(mel, cfg.log_floor_power))
    frames, padded = frame_count(x.size, cfg)
    duration = (
        original_duration_s
        if original_duration_s is not None
        else Decimal(x.size) / Decimal(cfg.sample_rate_hz)
    )
    timing = TimingMap(cfg.sample_rate_hz, cfg.hop_length, cfg.win_length, frames, duration, padded)
    return FloatLogMel(np.ascontiguousarray(db), timing, cfg.config_id)
