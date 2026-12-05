"""T047 - byte-identical outputs on repeat (SC-105) and the declared cross-platform tolerance."""

from __future__ import annotations

import hashlib
import tomllib
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.pipeline import convert

ROOT = Path(__file__).resolve().parents[2]
SIGNALS = ROOT / "fixtures" / "signals"


def _digests(folder: Path) -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}


@pytest.mark.parametrize("name", sorted(p.name for p in SIGNALS.glob("*.wav")))
def test_repeat_conversion_identical(tmp_path: Path, make_config: Any, name: str) -> None:
    cfg = make_config()
    convert(SIGNALS / name, tmp_path / "a", cfg)
    convert(SIGNALS / name, tmp_path / "b", cfg, force=True)
    a, b = _digests(tmp_path / "a"), _digests(tmp_path / "b")
    assert len(a) == 3
    assert a == b


def test_declared_tolerance_is_in_feature_config() -> None:
    cfg = tomllib.loads(
        (ROOT / "configs" / "features" / "pare-logmel-ref-v1.toml").read_text(encoding="utf-8")
    )
    assert cfg["cross_platform_atol_db"] == 1e-6


def test_float_features_within_tolerance_of_recomputation(tmp_path: Path, make_config: Any) -> None:
    from pare.audio import load_wav, normalize
    from pare.config.limits import Limits
    from pare.features import REFERENCE_CONFIG, log_mel_db

    rec = convert(SIGNALS / "sweep-100-7000hz-2s.wav", tmp_path / "a", make_config())
    stored = np.load(rec.npy_path, allow_pickle=False)
    pcm = normalize(load_wav(SIGNALS / "sweep-100-7000hz-2s.wav", Limits())).samples
    recomputed = log_mel_db(pcm, REFERENCE_CONFIG).db.astype(np.float32)
    np.testing.assert_allclose(
        stored, recomputed, rtol=0, atol=REFERENCE_CONFIG.cross_platform_atol_db
    )
