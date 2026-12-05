"""T052 - visualisation of exact decoded values (FR-010); BLOCKED without extra ``viz``."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import pytest

pytest.importorskip("matplotlib", reason="BLOCKED: optional extra 'viz' not installed")

from pare.pipeline import convert, reconstruct
from pare.viz.render import pxr_panel_array, render

SIGNALS = Path(__file__).resolve().parents[2] / "fixtures" / "signals"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_render_all_panels(tmp_path: Path, make_config: Any) -> None:
    wav = SIGNALS / "two-tone-440-3000hz.wav"
    rec = convert(wav, tmp_path / "out", make_config())
    sources = [wav, Path(rec.pxr_path), Path(rec.sidecar_path), Path(rec.npy_path)]
    before = [_sha(p) for p in sources]
    png = tmp_path / "fig.png"
    info = render(wav, png, kind="all", pxr=Path(rec.pxr_path))
    assert png.read_bytes().startswith(b"\x89PNG")
    assert set(info.panels) == {"waveform", "logmel", "pxr"}
    assert any("display only" in label for label in info.labels)
    assert [_sha(p) for p in sources] == before


def test_pxr_panel_values_are_exact(tmp_path: Path, make_config: Any) -> None:
    rec = convert(SIGNALS / "tone-500hz-1s.wav", tmp_path / "out", make_config())
    exact = reconstruct(rec.pxr_path, rec.sidecar_path).gray
    shown = pxr_panel_array(Path(rec.pxr_path))
    np.testing.assert_array_equal(shown, exact[::-1])  # displayed with the highest band on top


def test_pxr_only_render(tmp_path: Path, make_config: Any) -> None:
    rec = convert(SIGNALS / "tone-500hz-1s.wav", tmp_path / "out", make_config())
    info = render(Path(rec.pxr_path), tmp_path / "p.png", kind="pxr")
    assert info.panels == ["pxr"]
    assert info.labels == ["PXR decoded values (grayscale, exact)"]
