"""T035 - strict native PXR1 decoder (pxr-format.md §3, §4, §9)."""

from __future__ import annotations

import numpy as np

from pare.pxr import PxrLimits
from pare.pxr.native.decoder import decode_pxr

WORKED = b"PXR1\n4,2\nRGB\nP:FF0000,FFFFFF,000000\n*2:@0 @1 @2\n@1 @1 @2 @0"
R, W, K = [255, 0, 0], [255, 255, 255], [0, 0, 0]


def test_worked_example_eight_cells() -> None:
    out = decode_pxr(WORKED, PxrLimits())
    assert out.shape == (2, 4, 3) and out.dtype == np.uint8
    assert out.tolist() == [[R, R, W, K], [W, W, K, R]]


def test_readable_and_compact_profiles_decode_identically() -> None:
    compact = b"PXR1\n4,2\nRGB\nP:FF0000,FFFFFF,000000\n*2:@0 @1 @2 *2:@1 @2 @0"
    np.testing.assert_array_equal(decode_pxr(compact, PxrLimits()), decode_pxr(WORKED, PxrLimits()))


def test_whitespace_and_newline_placement_irrelevant() -> None:
    odd = b"PXR1\n4,2\nRGB\n  P:FF0000,FFFFFF,000000\n\n*2:@0\t@1\n\n@2 @1\n@1 @2\t\t@0\n\n"
    np.testing.assert_array_equal(decode_pxr(odd, PxrLimits()), decode_pxr(WORKED, PxrLimits()))


def test_literal_and_repeated_literal_expansions() -> None:
    doc = b"PXR1\n3,2\nRGB\n*3:0A0B0C\n0A0B0C *2:FFFFFF"
    out = decode_pxr(doc, PxrLimits())
    assert out[0].tolist() == [[10, 11, 12]] * 3
    assert out[1].tolist() == [[10, 11, 12], W, W]


def test_rgba_document_has_four_channels() -> None:
    out = decode_pxr(b"PXR1\n2,1\nRGBA\n00000080 *1:FFFFFFFF", PxrLimits())
    assert out.shape == (1, 2, 4)
    assert out[0, 0].tolist() == [0, 0, 0, 128]


def test_bounds_computed_before_allocation() -> None:
    # 4096 x 4096 declared, a single repetition claiming every cell: legal and expands exactly.
    doc = b"PXR1\n4096,4096\nRGB\n*16777216:000000"
    out = decode_pxr(doc, PxrLimits())
    assert out.shape == (4096, 4096, 3)
    assert int(out.max()) == 0
