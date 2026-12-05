"""T046 - retention of originals and audited deletion (Principle I, FR-007, research R-019)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.audio import load_wav, normalize
from pare.config.limits import Limits
from pare.errors import RetentionRefused, VerificationError
from pare.pipeline import convert, reconstruct
from pare.provenance.retention import is_deleted
from pare.provenance.store import ContentStore
from pare.pxr.native.codec import NativePxrCodec

SIGNALS = Path(__file__).resolve().parents[2] / "fixtures" / "signals"
WAV = SIGNALS / "sweep-stereo-44k1.wav"


def _sha(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def test_retain_stores_originals_and_lineage_resolves(tmp_path: Path, make_config: Any) -> None:
    cfg = make_config(retention={"default_policy": "retain"})
    rec = convert(WAV, tmp_path / "out", cfg)
    data = tmp_path / "data"
    wav_hex = rec.wav_sha256.removeprefix("sha256:")
    pcm_hex = rec.pcm16_sha256.removeprefix("sha256:")
    stored_wav = data / "recordings" / f"{wav_hex}.wav"
    stored_pcm = data / "pcm" / f"{pcm_hex}.pcm16"
    assert stored_wav.read_bytes() == WAV.read_bytes()
    assert _sha(stored_pcm.read_bytes()) == rec.pcm16_sha256
    lineage = json.loads(Path(rec.sidecar_path).read_text(encoding="utf-8"))["lineage"]
    assert lineage["wav_sha256"] == _sha(stored_wav.read_bytes())
    assert lineage["pcm16_sha256"] == _sha(stored_pcm.read_bytes())
    assert lineage["float_features_sha256"] == _sha(Path(rec.npy_path).read_bytes())
    # re-normalising the stored WAV reproduces the stored PCM bytes exactly
    again = normalize(load_wav(stored_wav, Limits()))
    assert again.pcm16 == stored_pcm.read_bytes()
    pcm = np.frombuffer(stored_pcm.read_bytes(), dtype="<i2")
    assert pcm.size == again.samples.size
    assert rec.retention == "retain"


def test_delete_after_features(tmp_path: Path, make_config: Any) -> None:
    cfg = make_config(retention={"default_policy": "delete_after_features"})
    rec = convert(WAV, tmp_path / "out", cfg)
    data = tmp_path / "data"
    assert not list((data / "recordings").glob("*.wav"))
    assert not list((data / "pcm").glob("*.pcm16"))
    assert rec.retention == "deleted"
    events = [
        json.loads(line)
        for line in (data / "retention-log.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert {e["artifact_kind"] for e in events} == {"wav", "pcm16"}
    assert {e["sha256"] for e in events} == {rec.wav_sha256, rec.pcm16_sha256}
    assert all(
        e["policy"] == "delete_after_features" and e["at_utc"] and e["reason"] for e in events
    )
    store = ContentStore(data)
    assert is_deleted(rec.wav_sha256, store) and is_deleted(rec.pcm16_sha256, store)
    # PXR + sidecar still reconstruct exactly
    result = reconstruct(rec.pxr_path, rec.sidecar_path)
    assert result.gray.shape[0] == 80
    # deleted personal data is never silently regenerated
    with pytest.raises(RetentionRefused) as info:
        convert(WAV, tmp_path / "out2", cfg)
    assert info.value.code == "E-RETENTION-DELETED"


def test_retention_never_deletes_after_failed_verification(
    tmp_path: Path, make_config: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = NativePxrCodec.decode

    def corrupt(self: NativePxrCodec, data: bytes, *, limits: Any) -> np.ndarray:
        rgb = original(self, data, limits=limits).copy()
        rgb[0, 0, :] ^= 1
        return rgb

    monkeypatch.setattr(NativePxrCodec, "decode", corrupt)
    cfg = make_config(retention={"default_policy": "delete_after_features"})
    with pytest.raises(VerificationError):
        convert(WAV, tmp_path / "out", cfg)
    data = tmp_path / "data"
    assert len(list((data / "recordings").glob("*.wav"))) == 1
    assert not (data / "retention-log.jsonl").exists()
