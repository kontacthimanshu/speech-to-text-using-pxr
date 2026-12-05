"""WAV ingestion and reference normalisation (FR-001, FR-002)."""

from pare.audio.normalize import (
    REFERENCE_RULES,
    NormalizationRules,
    NormalizedAudio,
    normalize,
    quality_flags,
    to_pcm16,
)
from pare.audio.wav import RawAudio, WavInfo, inspect_wav, load_wav, load_wav_bytes

__all__ = [
    "REFERENCE_RULES",
    "NormalizationRules",
    "NormalizedAudio",
    "RawAudio",
    "WavInfo",
    "inspect_wav",
    "load_wav",
    "load_wav_bytes",
    "normalize",
    "quality_flags",
    "to_pcm16",
]
