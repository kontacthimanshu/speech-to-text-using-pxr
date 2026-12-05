"""Reference normalisation: mean downmix, polyphase resample to 16 kHz (research R-004)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal
from math import gcd
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.signal import resample_poly

from pare.audio.wav import RawAudio


@dataclass(frozen=True)
class NormalizationRules:
    downmix: str = "mean"
    target_rate_hz: int = 16000
    resampler: str = "resample_poly"
    kaiser_beta: float = 5.0
    gain: str = "none"
    dc: str = "none"
    trim: str = "none"
    pcm16_scale: int = 32768


REFERENCE_RULES = NormalizationRules()

#: Thresholds for informational quality flags (never block conversion).
SILENT_PEAK = 1e-6
LOW_AMPLITUDE_PEAK = 10 ** (-50 / 20)
CLIP_LEVEL = 0.999
DC_OFFSET = 0.1


@dataclass(frozen=True)
class NormalizedAudio:
    samples: NDArray[np.float64]
    sample_rate_hz: int
    pcm16: bytes
    pcm16_sha256: str
    original_duration_s: Decimal
    rules: dict[str, Any]
    saturated_samples: int
    quality_flags: frozenset[str]


def quality_flags(mono: NDArray[np.float64]) -> frozenset[str]:
    flags: set[str] = set()
    peak = float(np.max(np.abs(mono))) if mono.size else 0.0
    if peak <= SILENT_PEAK:
        flags.add("silent")
    elif peak < LOW_AMPLITUDE_PEAK:
        flags.add("low_amplitude")
    if mono.size and int(np.sum(np.abs(mono) >= CLIP_LEVEL)) >= 2:
        flags.add("clipped")
    if mono.size and abs(float(np.mean(mono))) > DC_OFFSET:
        flags.add("dc_offset")
    return frozenset(flags)


def to_pcm16(samples: NDArray[np.float64], scale: int = 32768) -> tuple[bytes, int]:
    """Canonical PCM16: ``clip(round_half_even(x * scale), -32768, 32767)``; counts saturation."""
    scaled = np.rint(samples * scale)
    saturated = int(np.sum((scaled > 32767) | (scaled < -32768)))
    pcm = np.clip(scaled, -32768, 32767).astype("<i2")
    return pcm.tobytes(), saturated


def normalize(audio: RawAudio, rules: NormalizationRules = REFERENCE_RULES) -> NormalizedAudio:
    """Mono by arithmetic mean, then ``resample_poly`` (Kaiser beta) to the target rate."""
    channels = audio.samples
    mono = channels[:, 0].copy() if channels.shape[1] == 1 else channels.mean(axis=1)
    rate = audio.info.sample_rate_hz
    divisor = gcd(rules.target_rate_hz, rate)
    up, down = rules.target_rate_hz // divisor, rate // divisor
    if up == down == 1:
        resampled = mono
    else:
        resampled = resample_poly(mono, up, down, window=("kaiser", rules.kaiser_beta))
    resampled = np.ascontiguousarray(resampled, dtype=np.float64)
    pcm16, saturated = to_pcm16(resampled, rules.pcm16_scale)
    record = {
        "downmix": rules.downmix,
        "resampler": f"{rules.resampler}/kaiser{rules.kaiser_beta}",
        "up": up,
        "down": down,
        "gain": rules.gain,
        "dc": rules.dc,
        "trim": rules.trim,
        "target_rate_hz": rules.target_rate_hz,
        "pcm16": f"round_half_even(x*{rules.pcm16_scale}), saturating",
    }
    return NormalizedAudio(
        samples=resampled,
        sample_rate_hz=rules.target_rate_hz,
        pcm16=pcm16,
        pcm16_sha256="sha256:" + hashlib.sha256(pcm16).hexdigest(),
        original_duration_s=audio.info.duration,
        rules=record,
        saturated_samples=saturated,
        quality_flags=quality_flags(mono),
    )
