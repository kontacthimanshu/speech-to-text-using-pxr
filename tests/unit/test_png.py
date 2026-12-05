"""T041 - stdlib-only PNG codec used by the reference backend."""

from __future__ import annotations

import struct
import zlib

import numpy as np
import pytest

from pare.errors import PxrRefused
from pare.pxr import PxrLimits
from pare.pxr.png import read_png, write_png_rgb8

SIG = b"\x89PNG\r\n\x1a\n"


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def png(
    w: int,
    h: int,
    raw: bytes,
    *,
    depth: int = 8,
    colour: int = 2,
    interlace: int = 0,
    extra: bytes = b"",
) -> bytes:
    ihdr = struct.pack(">IIBBBBB", w, h, depth, colour, 0, 0, interlace)
    return (
        SIG
        + chunk(b"IHDR", ihdr)
        + extra
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else (b if pb <= pc else c)


def filtered(img: np.ndarray, kinds: list[int]) -> bytes:
    """Independent filter encoder (PNG spec §9) for an 8-bit image of shape (h, w, bpp)."""
    h, w, bpp = img.shape
    out = bytearray()
    prev = np.zeros(w * bpp, dtype=np.int64)
    for y in range(h):
        line = img[y].reshape(-1).astype(np.int64)
        kind = kinds[y % len(kinds)]
        enc = np.zeros_like(line)
        for i in range(line.size):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            pred = [0, a, b, (a + b) // 2, paeth(int(a), int(b), int(c))][kind]
            enc[i] = (line[i] - pred) % 256
        out.append(kind)
        out.extend(enc.astype(np.uint8).tobytes())
        prev = line
    return bytes(out)


def test_writer_reader_round_trip() -> None:
    rng = np.random.Generator(np.random.PCG64(1))
    rgb = rng.integers(0, 256, (7, 13, 3), dtype=np.uint8)
    data = write_png_rgb8(rgb)
    assert data.startswith(SIG)
    np.testing.assert_array_equal(read_png(data, PxrLimits()), rgb)


@pytest.mark.parametrize("colour", [2, 6])
def test_all_filter_types(colour: int) -> None:
    bpp = 3 if colour == 2 else 4
    rng = np.random.Generator(np.random.PCG64(2))
    img = rng.integers(0, 256, (10, 9, bpp), dtype=np.uint8)
    if colour == 6:
        img[:, :, 3] = 255
    data = png(9, 10, filtered(img, [0, 1, 2, 3, 4]), colour=colour)
    np.testing.assert_array_equal(read_png(data, PxrLimits()), img[:, :, :3])


def test_rgba_with_transparency_refused() -> None:
    img = np.zeros((1, 2, 4), dtype=np.uint8)
    img[0, 0, 3] = 255
    with pytest.raises(PxrRefused) as info:
        read_png(png(2, 1, filtered(img, [0]), colour=6), PxrLimits())
    assert info.value.code == "E-PNG-UNSUPPORTED"


@pytest.mark.parametrize(
    ("kwargs", "w"),
    [
        ({"interlace": 1}, 3),
        ({"depth": 16}, 6),
        ({"colour": 3}, 1),
        ({"colour": 4}, 2),
        ({"colour": 0}, 1),
    ],
)
def test_unsupported_variants_refused(kwargs: dict[str, int], w: int) -> None:
    data = png(1, 1, b"\x00" + b"\x00" * w, **kwargs)
    with pytest.raises(PxrRefused) as info:
        read_png(data, PxrLimits())
    assert info.value.code == "E-PNG-UNSUPPORTED"


def test_crc_mismatch_refused() -> None:
    good = write_png_rgb8(np.zeros((1, 1, 3), dtype=np.uint8))
    bad = bytearray(good)
    bad[29] ^= 0xFF  # inside the IHDR CRC
    with pytest.raises(PxrRefused):
        read_png(bytes(bad), PxrLimits())


def test_bad_signature_and_ihdr_refused() -> None:
    with pytest.raises(PxrRefused):
        read_png(b"GIF89a", PxrLimits())
    with pytest.raises(PxrRefused):
        read_png(png(0, 1, b"\x00"), PxrLimits())


def test_dimensions_bounded_before_inflate() -> None:
    bomb = SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", 5000, 5000, 8, 2, 0, 0, 0))
    bomb += chunk(b"IDAT", zlib.compress(b"\x00" * (5001 * 300))) + chunk(b"IEND", b"")
    with pytest.raises(PxrRefused) as info:
        read_png(bomb, PxrLimits())
    assert "4096" in str(info.value.required)


def test_decompression_capped() -> None:
    # declares 2x1 but inflates to far more than the expected 2*(1+6) bytes
    data = png(2, 1, b"\x00" * 1_000_000)
    with pytest.raises(PxrRefused):
        read_png(data, PxrLimits())
