"""T050 - US1 public library names exist, are exported and match contracts/python-api.md."""

from __future__ import annotations

import importlib
import inspect

import numpy as np
import pytest

EXPORTS = {
    "pare.audio": [
        "inspect_wav",
        "load_wav",
        "normalize",
        "REFERENCE_RULES",
        "WavInfo",
        "RawAudio",
        "NormalizedAudio",
        "NormalizationRules",
    ],
    "pare.features": [
        "REFERENCE_CONFIG",
        "load_feature_config",
        "stft_power",
        "mel_filterbank",
        "log_mel_db",
        "AcousticFeatureConfig",
        "GrayscaleMapping",
        "FloatLogMel",
        "TimingMap",
    ],
    "pare.quantize": ["to_gray", "from_gray", "QuantizationStats"],
    "pare.pxr": [
        "PxrCodec",
        "PxrLimits",
        "get_codec",
        "write_acoustic_pxr",
        "read_acoustic_pxr",
        "DecodedPxrMatrix",
        "PXRArtifact",
        "SidecarInput",
    ],
    "pare.pxr.png": ["write_png_rgb8", "read_png"],
    "pare.provenance.retention": [
        "RetentionPolicy",
        "store_originals",
        "apply_retention",
        "is_deleted",
    ],
    "pare.pipeline": [
        "convert",
        "convert_batch",
        "reconstruct",
        "CancelToken",
        "ConversionRecord",
        "BatchReport",
        "Reconstruction",
    ],
}

PARAMS = {
    ("pare.audio", "inspect_wav"): ["path", "limits"],
    ("pare.audio", "load_wav"): ["path", "limits"],
    ("pare.audio", "normalize"): ["audio", "rules"],
    ("pare.features", "load_feature_config"): ["config_id_or_path"],
    ("pare.features", "stft_power"): ["pcm", "cfg"],
    ("pare.features", "mel_filterbank"): ["cfg"],
    ("pare.features", "log_mel_db"): ["pcm", "cfg"],
    ("pare.quantize", "to_gray"): ["m", "mapping"],
    ("pare.quantize", "from_gray"): ["v", "mapping"],
    ("pare.pxr", "get_codec"): ["backend"],
    ("pare.pxr", "write_acoustic_pxr"): ["gray", "meta", "out", "codec"],
    ("pare.pxr", "read_acoustic_pxr"): ["pxr", "sidecar", "limits"],
    ("pare.pipeline", "convert"): ["wav", "out_dir", "cfg"],
    ("pare.pipeline", "convert_batch"): ["items", "out_dir", "cfg", "jobs", "cancel"],
    ("pare.pipeline", "reconstruct"): ["pxr", "sidecar"],
    ("pare.provenance.retention", "store_originals"): ["recording", "normalized", "store"],
    ("pare.provenance.retention", "apply_retention"): ["record", "store"],
    ("pare.provenance.retention", "is_deleted"): ["sha256", "store"],
}


@pytest.mark.parametrize(("module", "names"), sorted(EXPORTS.items()))
def test_exports(module: str, names: list[str]) -> None:
    mod = importlib.import_module(module)
    for name in names:
        assert hasattr(mod, name), f"{module}.{name}"
        if hasattr(mod, "__all__"):
            assert name in mod.__all__, f"{module}.__all__ lacks {name}"


@pytest.mark.parametrize(("key", "params"), sorted(PARAMS.items()))
def test_signatures(key: tuple[str, str], params: list[str]) -> None:
    func = getattr(importlib.import_module(key[0]), key[1])
    names = list(inspect.signature(func).parameters)
    assert names[: len(params)] == params


@pytest.mark.parametrize("backend", ["native", "reference"])
def test_codecs_satisfy_protocol(backend: str) -> None:
    from pare.pxr import PxrCodec, get_codec

    codec = get_codec(backend)  # type: ignore[arg-type]
    assert isinstance(codec, PxrCodec)
    assert isinstance(codec.name, str) and isinstance(codec.version, str)


def test_native_codec_round_trip_via_protocol() -> None:
    from pare.pxr import PxrLimits, get_codec

    codec = get_codec("native")
    rgb = np.zeros((2, 3, 3), dtype=np.uint8)
    assert np.array_equal(codec.decode(codec.encode(rgb), limits=PxrLimits()), rgb)


def test_reference_config_id() -> None:
    from pare.features import REFERENCE_CONFIG

    assert REFERENCE_CONFIG.config_id == "pare-logmel-ref-v1"
