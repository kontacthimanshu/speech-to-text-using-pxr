"""Acoustic feature extraction: periodic-Hann STFT, HTK Mel, log-Mel dB (FR-003)."""

from pare.features.config import AcousticFeatureConfig, GrayscaleMapping, load_feature_config
from pare.features.logmel import FloatLogMel, TimingMap, log_mel_db
from pare.features.mel import hz_to_mel, mel_filterbank, mel_to_hz
from pare.features.stft import frame_count, hann_periodic, stft_power

REFERENCE_CONFIG: AcousticFeatureConfig = load_feature_config("pare-logmel-ref-v1")

__all__ = [
    "REFERENCE_CONFIG",
    "AcousticFeatureConfig",
    "FloatLogMel",
    "GrayscaleMapping",
    "TimingMap",
    "frame_count",
    "hann_periodic",
    "hz_to_mel",
    "load_feature_config",
    "log_mel_db",
    "mel_filterbank",
    "mel_to_hz",
    "stft_power",
]
