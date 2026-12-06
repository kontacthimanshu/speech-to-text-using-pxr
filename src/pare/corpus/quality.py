"""Accept/quarantine rules for generated audio (contracts/corpus-manifest.md §3)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import numpy as np

from pare.audio import load_wav_bytes
from pare.config.limits import Limits
from pare.errors import AudioRefused

MIN_DURATION_S = 0.1
SILENT_RMS_DBFS = -60.0
CLIP_LEVEL = 0.999
MAX_CLIPPED_FRACTION = 0.01


@dataclass(frozen=True)
class QualityResult:
    disposition: str
    reason: str | None
    duration_s: float | None = None
    rms_dbfs: float | None = None
    clipped_fraction: float | None = None

    @property
    def accepted(self) -> bool:
        return self.disposition == "accepted"


def _quarantine(reason: str, **metrics: Any) -> QualityResult:
    return QualityResult(f"quarantined:{reason}", reason, **metrics)


def assess_wav(
    wav: bytes,
    limits: Limits | None = None,
    *,
    provider_error: str | None = None,
    expected_duration_s: float | None = None,
    duration_tolerance_s: float = 0.0,
    expect_silence: bool = False,
) -> QualityResult:
    """Apply the quarantine rules; quarantined audio is retained but never counted."""
    if provider_error is not None:
        return _quarantine("provider_error")
    lim = limits or Limits()
    try:
        raw = load_wav_bytes(wav, lim)
    except AudioRefused as exc:
        return _quarantine("too_long" if exc.code == "E-AUDIO-TOO-LONG" else "audio_refused")
    mono = raw.samples.mean(axis=1)
    duration = raw.info.duration_s
    rms = float(np.sqrt(np.mean(mono**2))) if mono.size else 0.0
    rms_db = 20 * np.log10(rms) if rms > 0 else -np.inf
    clipped = float(np.mean(np.abs(mono) >= CLIP_LEVEL)) if mono.size else 0.0
    metrics = {"duration_s": duration, "rms_dbfs": float(rms_db), "clipped_fraction": clipped}
    if duration < MIN_DURATION_S:
        return _quarantine("too_short", **metrics)
    if duration > lim.max_duration_s:
        return _quarantine("too_long", **metrics)
    if rms_db < SILENT_RMS_DBFS and not expect_silence:  # non-speech targets may be silent
        return _quarantine("silent", **metrics)
    if clipped > MAX_CLIPPED_FRACTION:
        return _quarantine("clipped", **metrics)
    if expected_duration_s is not None and abs(duration - expected_duration_s) > (
        duration_tolerance_s
    ):
        return _quarantine("augmentation_duration", **metrics)
    return QualityResult("accepted", None, **metrics)


def counted(samples: Iterable[Any]) -> list[Any]:
    """Samples that count: quarantined and invalid samples are retained but excluded."""
    return [s for s in samples if s.quality_disposition == "accepted"]
