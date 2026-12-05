"""T045 - reconstruction reads only the PXR and its sidecar (US1 scenario 7, FR-008, SC-104)."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np

from pare.pipeline import convert, reconstruct

SIGNALS = Path(__file__).resolve().parents[2] / "fixtures" / "signals"


def test_reconstruct_opens_only_pxr_and_sidecar(
    tmp_path: Path, make_config: Any, file_access_recorder: Any
) -> None:
    rec = convert(SIGNALS / "two-tone-440-3000hz.wav", tmp_path / "out", make_config())
    file_access_recorder.paths = []
    result = reconstruct(rec.pxr_path, rec.sidecar_path)
    opened = {
        Path(p).resolve()
        for p in file_access_recorder.paths
        if Path(p).suffix in {".pxr", ".json", ".wav", ".npy", ".pcm16"}
    }
    assert opened == {Path(rec.pxr_path).resolve(), Path(rec.sidecar_path).resolve()}
    assert not ({".wav", ".npy", ".pcm16"} & file_access_recorder.opened_suffixes())

    np.testing.assert_allclose(
        result.db, -100.0 + 100.0 * result.gray.astype(np.float64) / 255.0, atol=1e-5
    )
    sidecar = json.loads(Path(rec.sidecar_path).read_text(encoding="utf-8"))
    t = np.arange(result.gray.shape[1])
    np.testing.assert_allclose(result.frame_start_s, 160 * t / 16000)
    np.testing.assert_allclose(result.frame_center_s, (160 * t + 200) / 16000)
    assert result.original_duration_s == Decimal(sidecar["timing"]["original_duration_s"])
    assert result.gray.shape == (80, sidecar["timing"]["n_frames"])


def test_reconstruction_matches_float_features_within_quantization(
    tmp_path: Path, make_config: Any
) -> None:
    rec = convert(SIGNALS / "tone-2000hz-1s.wav", tmp_path / "out", make_config())
    result = reconstruct(rec.pxr_path, rec.sidecar_path)
    floats = np.load(rec.npy_path, allow_pickle=False)
    inside = (floats >= -100) & (floats <= 0)
    assert np.all(np.abs(result.db[inside] - floats[inside]) <= 100 / 510 + 1e-4)
