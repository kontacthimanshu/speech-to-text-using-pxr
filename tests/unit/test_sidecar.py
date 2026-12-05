"""T042 - acoustic PXR sidecar schema v1 (acoustic-pxr-profile.md §2)."""

from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

import pytest

from pare.errors import SidecarRefused
from pare.features import REFERENCE_CONFIG
from pare.pxr.sidecar import (
    Sidecar,
    check_binding,
    check_feature_config,
    parse_sidecar,
    sidecar_bytes,
)

PXR = b"PXR1\n2,80\nRGB\n" + b"\n".join([b"*2:000000"] * 80)


def contract_example() -> dict[str, Any]:
    feature = {**REFERENCE_CONFIG.model_dump(mode="json"), "sha256": REFERENCE_CONFIG.sha256}
    return {
        "schema_version": 1,
        "profile": "pare-acoustic-pxr1-v1",
        "pxr": {
            "sha256": "sha256:" + hashlib.sha256(PXR).hexdigest(),
            "grammar": "PXR1",
            "pixel_format": "RGB",
            "width": 2,
            "height": 80,
            "codec_backend": "native",
            "codec_version": "pare-pxr1-native/0.1.0",
            "reference_conformance": "verified",
        },
        "axes": {
            "rows": "mel_band_descending",
            "columns": "time_frame_ascending",
            "row0_mel_index": 79,
        },
        "feature_config": feature,
        "mapping": {
            "mapping_id": "pare-gray-fixed-v1",
            "db_min": -100.0,
            "db_max": 0.0,
            "levels": 256,
            "rounding": "half_even",
            "channels": "rgb_equal",
            "alpha": "none",
        },
        "timing": {
            "sample_rate_hz": 16000,
            "hop_length": 160,
            "win_length": 400,
            "n_frames": 2,
            "time_origin_s": "0",
            "frame_start_formula": "hop_length*t/sample_rate_hz",
            "frame_center_formula": "(hop_length*t+win_length/2)/sample_rate_hz",
            "original_duration_s": "0.035000",
            "padded_samples_at_end": 0,
        },
        "quantization": {
            "in_range_count": 160,
            "below_floor_count": 0,
            "above_ceiling_count": 0,
            "max_abs_error_normalized": 0.0019607,
            "mean_abs_error_db": 0.098,
        },
        "lineage": {
            "recording_id": "rec_x",
            "wav_sha256": "sha256:" + "a" * 64,
            "pcm16_sha256": "sha256:" + "b" * 64,
            "float_features_sha256": "sha256:" + "c" * 64,
            "pare_version": "0.1.0",
            "git_revision": "abc",
            "env_fingerprint_id": "sha256:" + "d" * 64,
        },
    }


def raw(d: dict[str, Any]) -> bytes:
    return json.dumps(d).encode()


def test_round_trips_every_contract_field() -> None:
    example = contract_example()
    sc = parse_sidecar(raw(example))
    assert isinstance(sc, Sidecar)
    assert json.loads(sidecar_bytes(sc)) == example


def test_canonical_bytes_deterministic() -> None:
    a = sidecar_bytes(parse_sidecar(raw(contract_example())))
    shuffled = dict(reversed(list(contract_example().items())))
    b = sidecar_bytes(parse_sidecar(raw(shuffled)))
    assert a == b
    assert a.endswith(b"}\n") and b"\r" not in a
    assert a.startswith(b'{\n  "axes"')


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(extra=1),
        lambda d: d["pxr"].update(colour="x"),
        lambda d: d.update(schema_version=2),
        lambda d: d["timing"].update(n_frames="two"),
        lambda d: d.pop("lineage"),
    ],
)
def test_schema_refusals(mutate: Any) -> None:
    d = contract_example()
    mutate(d)
    with pytest.raises(SidecarRefused) as info:
        parse_sidecar(raw(d))
    assert info.value.code == "E-SIDECAR-SCHEMA"


def test_invalid_json_refused() -> None:
    with pytest.raises(SidecarRefused) as info:
        parse_sidecar(b"{not json")
    assert info.value.code == "E-SIDECAR-SCHEMA"


@pytest.mark.parametrize("value", ["C:/Users/x/a.wav", "/home/x/a.wav", "\\\\server\\share\\a"])
def test_absolute_paths_refused(value: str) -> None:
    d = contract_example()
    d["lineage"]["recording_id"] = value
    with pytest.raises(SidecarRefused) as info:
        parse_sidecar(raw(d))
    assert info.value.code == "E-SIDECAR-SCHEMA"
    assert info.value.field is not None


def test_s01_hash_binding() -> None:
    sc = parse_sidecar(raw(contract_example()))
    check_binding(sc, PXR, width=2, height=80)
    with pytest.raises(SidecarRefused) as info:
        check_binding(sc, PXR + b" ", width=2, height=80)
    assert info.value.code == "E-SIDECAR-MISMATCH"


def test_s02_dimension_binding() -> None:
    sc = parse_sidecar(raw(contract_example()))
    with pytest.raises(SidecarRefused) as info:
        check_binding(sc, PXR, width=3, height=80)
    assert info.value.code == "E-SIDECAR-MISMATCH"


def test_feature_config_hash_mismatch_never_migrated() -> None:
    d = contract_example()
    check_feature_config(parse_sidecar(raw(d)), REFERENCE_CONFIG)
    d2 = copy.deepcopy(d)
    d2["feature_config"]["sha256"] = "sha256:" + "0" * 64
    with pytest.raises(SidecarRefused) as info:
        check_feature_config(parse_sidecar(raw(d2)), REFERENCE_CONFIG)
    assert info.value.code == "E-SIDECAR-CONFIG-MISMATCH"
    d3 = copy.deepcopy(d)
    d3["feature_config"]["config_id"] = "other-config"
    with pytest.raises(SidecarRefused) as info:
        check_feature_config(parse_sidecar(raw(d3)), REFERENCE_CONFIG)
    assert info.value.code == "E-SIDECAR-CONFIG-MISMATCH"
