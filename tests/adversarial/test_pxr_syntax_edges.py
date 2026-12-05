"""Further strict-decoder refusals and writer guards (pxr-format.md section 4, FR-005, FR-052)."""

from __future__ import annotations

import numpy as np
import pytest

from pare.errors import PxrRefused, VerificationError
from pare.pxr import PxrLimits
from pare.pxr.native.decoder import decode_pxr
from pare.pxr.native.lexer import decode_text, word_position
from pare.pxr.native.writer import encode_pxr


@pytest.mark.parametrize(
    ("doc", "rule"),
    [
        (b"", "R-16"),
        (b"\nPXR1\n1,1\nRGB\nFFFFFF", "R-16"),
        (b"PXR1", "R-16"),
        (b"PXR1 2\n1,1\nRGB\nFFFFFF", "R-01"),
        (b"PXR1\n1x1\nRGB\nFFFFFF", "R-03"),
        (b"PXR1\n2,1\nRGB\nP:000000,,FFFFFF\n@0 @0", "R-08"),
        (b"PXR1\n2,1\nRGB\n*2FFFFFF", "R-11"),
        (b"PXR1\n2,1\nRGB\n*2:", "R-15"),
        (b"PXR1\n2,1\nRGB\n*x:FFFFFF", "R-11"),
        (b"PXR1\n2,1\nRGB\n*99999999999999999999:FFFFFF", "R-11"),
        (b"PXR1\n2,1\nRGB\nP:000000\n@0 @x", "R-09"),
        (b"PXR1\n2,1\nRGB\nP:000000\n@0 @99999999999", "R-09"),
    ],
)
def test_syntax_refusals(doc: bytes, rule: str) -> None:
    with pytest.raises(PxrRefused) as info:
        decode_pxr(doc, PxrLimits())
    assert info.value.rule == rule, info.value


def test_byte_order_mark_refused() -> None:
    with pytest.raises(PxrRefused) as info:
        decode_text(b"\xef\xbb\xbfPXR1\n1,1\nRGB\nFFFFFF")
    assert info.value.code == "E-PXR-SYNTAX"


def test_word_position_past_the_end_points_at_document_end() -> None:
    text = "PXR1\n2,1\nRGB\nFFFFFF FFFFFF"
    body = len("PXR1\n2,1\nRGB\n")
    assert word_position(text, body, 99) == word_position(text, len(text), 0)


def test_writer_rejects_bad_arrays() -> None:
    with pytest.raises(PxrRefused):
        encode_pxr(np.zeros((2, 2), dtype=np.uint8))
    with pytest.raises(PxrRefused):
        encode_pxr(np.zeros((2, 2, 3), dtype=np.int16))
    with pytest.raises(PxrRefused):
        encode_pxr(np.zeros((0, 2, 3), dtype=np.uint8))


def test_rgba_round_trip() -> None:
    rgba = np.arange(2 * 3 * 4, dtype=np.uint8).reshape(2, 3, 4)
    np.testing.assert_array_equal(decode_pxr(encode_pxr(rgba), PxrLimits()), rgba)


def test_writer_verification_catches_a_broken_encoder(monkeypatch: pytest.MonkeyPatch) -> None:
    from pare.pxr.native import decoder

    monkeypatch.setattr(decoder, "decode_pxr", lambda *_a, **_k: np.zeros((1, 1, 3)))
    with pytest.raises(VerificationError):
        encode_pxr(np.full((2, 2, 3), 7, dtype=np.uint8), verify=True)
    assert encode_pxr(np.full((1, 1, 3), 7, dtype=np.uint8), verify=False).startswith(b"PXR1")
