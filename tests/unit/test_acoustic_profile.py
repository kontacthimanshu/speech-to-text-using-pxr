"""T043 - acoustic PXR profile A-01..A-04, orientation and the DecodedPxrMatrix type."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.errors import PxrRefused, SidecarRefused
from pare.pxr import PxrLimits, get_codec
from pare.pxr.acoustic import (
    DecodedPxrMatrix,
    TimingUnknownMatrix,
    decode_acoustic_document,
    read_acoustic_pxr,
    write_acoustic_pxr,
)


def _gray(t: int = 5) -> np.ndarray:
    g = np.zeros((80, t), dtype=np.uint8)
    g[:, :] = np.arange(80, dtype=np.uint8)[:, None]  # band m holds value m
    g[:, 0] = 200
    return g


def test_write_read_orientation(tmp_path: Path, make_sidecar_input: Any) -> None:
    gray = _gray()
    art = write_acoustic_pxr(gray, make_sidecar_input(5), tmp_path / "x.pxr", get_codec("native"))
    text = (tmp_path / "x.pxr").read_text(encoding="utf-8").split("\n")
    assert text[:3] == ["PXR1", "5,80", "RGB"]
    first_row = text[3] if not text[3].startswith("P:") else text[4]
    assert "4F4F4F" in first_row or "@" in first_row  # row 0 is band 79 (value 79 = 0x4F)
    decoded = read_acoustic_pxr(art.pxr_path, art.sidecar_path, PxrLimits())
    assert isinstance(decoded, DecodedPxrMatrix)
    np.testing.assert_array_equal(decoded.gray, gray)
    assert decoded.gray[79, 3] == 79  # cell (x=3, y=0) -> frame 3, band 79
    assert decoded.timing.n_frames == 5
    assert decoded.pxr_sha256 == art.pxr_sha256


def test_decoded_matrix_cannot_be_constructed_directly() -> None:
    with pytest.raises(TypeError):
        DecodedPxrMatrix(gray=_gray(), timing=None, sidecar=None, pxr_sha256="x")  # type: ignore[call-arg]


def test_missing_sidecar_gives_timing_unknown(tmp_path: Path, make_sidecar_input: Any) -> None:
    art = write_acoustic_pxr(
        _gray(), make_sidecar_input(5), tmp_path / "x.pxr", get_codec("native")
    )
    result = read_acoustic_pxr(art.pxr_path, None, PxrLimits())
    assert isinstance(result, TimingUnknownMatrix)
    assert not isinstance(result, DecodedPxrMatrix)
    assert result.timing_unknown is True
    np.testing.assert_array_equal(result.gray, _gray())


def test_sidecar_dimension_disagreement(tmp_path: Path, make_sidecar_input: Any) -> None:
    art = write_acoustic_pxr(
        _gray(), make_sidecar_input(5), tmp_path / "x.pxr", get_codec("native")
    )
    other = write_acoustic_pxr(
        _gray(6), make_sidecar_input(6), tmp_path / "y.pxr", get_codec("native")
    )
    with pytest.raises(SidecarRefused) as info:
        read_acoustic_pxr(art.pxr_path, other.sidecar_path, PxrLimits())
    assert info.value.code == "E-SIDECAR-MISMATCH"


@pytest.mark.parametrize(
    ("doc", "code"),
    [
        (b"PXR1\n1,80\nRGBA\n*80:000000FF", "E-PXR-NOT-GRAY"),  # A-01
        (b"PXR1\n1,80\nRGB\nFF0000 *79:000000", "E-PXR-NOT-GRAY"),  # A-02
        (b"PXR1\n1,81\nRGB\n*81:000000", "E-PXR-DIMENSION"),  # A-03
    ],
)
def test_profile_constraints(doc: bytes, code: str) -> None:
    with pytest.raises(PxrRefused) as info:
        decode_acoustic_document(doc, PxrLimits())
    assert info.value.code == code


def test_width_bound_a04() -> None:
    with pytest.raises(PxrRefused) as info:
        decode_acoustic_document(b"PXR1\n4097,80\nRGB\n*327760:000000", PxrLimits())
    assert info.value.code == "E-PXR-SYNTAX" and info.value.rule == "R-04"
    with pytest.raises(PxrRefused) as info2:
        decode_acoustic_document(b"PXR1\n3,80\nRGB\n*240:000000", PxrLimits(max_dimension=2))
    assert info2.value.rule == "R-04"
