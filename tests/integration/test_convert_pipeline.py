"""T044 - end-to-end WAV -> PXR conversion (US1 scenarios 1-2, data-model §7)."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.errors import AudioRefused, PareError, VerificationError
from pare.pipeline import convert
from pare.pxr.native.codec import NativePxrCodec

SIGNALS = Path(__file__).resolve().parents[2] / "fixtures" / "signals"
MALFORMED = Path(__file__).resolve().parents[2] / "fixtures" / "wav-malformed"
SUCCESS_STATES = [
    "pending",
    "validating",
    "normalising",
    "extracting",
    "quantizing",
    "encoding",
    "verifying",
    "succeeded",
]


def test_mono_16k_produces_three_artifacts(tmp_path: Path, make_config: Any) -> None:
    out = tmp_path / "out"
    rec = convert(SIGNALS / "tone-1000hz-1s.wav", out, make_config())
    assert rec.status == "succeeded"
    assert rec.state_history == SUCCESS_STATES
    names = sorted(p.name for p in out.iterdir())
    assert names == [
        "tone-1000hz-1s.logmel.npy",
        "tone-1000hz-1s.pxr",
        "tone-1000hz-1s.pxr.meta.json",
    ]
    lines = (out / "tone-1000hz-1s.pxr").read_text(encoding="utf-8").split("\n")
    assert lines[:3] == ["PXR1", "99,80", "RGB"]
    from pare.pxr import PxrLimits
    from pare.pxr.native.decoder import decode_pxr

    rgb = decode_pxr((out / "tone-1000hz-1s.pxr").read_bytes(), PxrLimits())
    assert np.all(rgb[:, :, 0] == rgb[:, :, 1]) and np.all(rgb[:, :, 1] == rgb[:, :, 2])
    features = np.load(out / "tone-1000hz-1s.logmel.npy", allow_pickle=False)
    assert features.dtype == np.float32 and features.shape == (80, 99)
    sidecar = json.loads((out / "tone-1000hz-1s.pxr.meta.json").read_text(encoding="utf-8"))
    assert sidecar["pxr"]["sha256"] == rec.pxr_sha256
    assert sidecar["lineage"]["float_features_sha256"] == rec.float_npy_sha256
    assert set(rec.timings_ms) >= {
        "decode",
        "normalise",
        "stft",
        "mel",
        "quantize",
        "encode",
        "verify",
    }
    assert rec.peak_rss_bytes > 0


def test_stereo_44k1_records_rules_and_original_duration(tmp_path: Path, make_config: Any) -> None:
    rec = convert(SIGNALS / "sweep-stereo-44k1.wav", tmp_path / "out", make_config())
    sidecar = json.loads(Path(rec.sidecar_path).read_text(encoding="utf-8"))
    assert Decimal(sidecar["timing"]["original_duration_s"]) == Decimal("1.000000")
    assert rec.normalization_rules["downmix"] == "mean"
    assert (rec.normalization_rules["up"], rec.normalization_rules["down"]) == (160, 441)


def test_refusal_records_state(tmp_path: Path, make_config: Any) -> None:
    with pytest.raises(AudioRefused) as info:
        convert(MALFORMED / "alaw.wav", tmp_path / "out", make_config())
    record = info.value.record  # type: ignore[attr-defined]
    assert record.status == "refused"
    assert record.state_history == ["pending", "validating", "refused"]
    assert record.refusal["code"] == "E-AUDIO-UNSUPPORTED-FORMAT"
    assert not (tmp_path / "out").exists() or not any((tmp_path / "out").iterdir())


def test_verification_mismatch_publishes_nothing(
    tmp_path: Path, make_config: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = NativePxrCodec.decode

    def corrupt(self: NativePxrCodec, data: bytes, *, limits: Any) -> np.ndarray:
        rgb = original(self, data, limits=limits).copy()
        rgb[0, 0, :] ^= 1
        return rgb

    monkeypatch.setattr(NativePxrCodec, "decode", corrupt)
    out = tmp_path / "out"
    with pytest.raises(VerificationError) as info:
        convert(SIGNALS / "tone-500hz-1s.wav", out, make_config())
    assert info.value.exit_code == 1
    assert info.value.record.status == "failed"  # type: ignore[attr-defined]
    assert info.value.record.state_history[-2:] == ["verifying", "failed"]  # type: ignore[attr-defined]
    assert not out.exists() or list(out.iterdir()) == []


def test_existing_outputs_refused_without_force(tmp_path: Path, make_config: Any) -> None:
    cfg = make_config()
    out = tmp_path / "out"
    convert(SIGNALS / "tone-250hz-1s.wav", out, cfg)
    with pytest.raises(PareError) as info:
        convert(SIGNALS / "tone-250hz-1s.wav", out, cfg)
    assert info.value.code == "E-OUTPUT-EXISTS"
    assert convert(SIGNALS / "tone-250hz-1s.wav", out, cfg, force=True).status == "succeeded"
