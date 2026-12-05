"""Stdlib-only PNG codec used by the reference backend (``zlib`` + ``struct``).

The writer emits 8-bit truecolour, filter type 0, one IDAT. The reader accepts 8-bit RGB and RGBA
(alpha must be 255: cssimg renders opaque RGB documents as RGBA), non-interlaced, all five filter
types, verifies every CRC and bounds dimensions and inflated size before decompressing.
"""

from __future__ import annotations

import struct
import zlib

import numpy as np
from numpy.typing import NDArray

from pare.errors import PxrRefused
from pare.pxr.port import PxrLimits

SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _unsupported(message: str, *, field: str, found: object, required: object) -> PxrRefused:
    return PxrRefused("E-PNG-UNSUPPORTED", message, field=field, found=found, required=required)


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def write_png_rgb8(rgb: NDArray[np.uint8]) -> bytes:
    """Lossless 8-bit RGB PNG (filter None on every row)."""
    height, width, channels = rgb.shape
    if channels != 3 or rgb.dtype != np.uint8:
        raise _unsupported(
            "writer accepts uint8[H, W, 3] only",
            field="matrix",
            found=f"{rgb.dtype}{rgb.shape}",
            required="uint8[H, W, 3]",
        )
    rows = np.zeros((height, 1 + width * 3), dtype=np.uint8)
    rows[:, 1:] = rgb.reshape(height, width * 3)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(rows.tobytes(), 6)
    return SIGNATURE + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def _chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    out = []
    offset = len(SIGNATURE)
    while offset < len(data):
        if offset + 8 > len(data):
            raise _unsupported(
                "truncated chunk header", field="chunk", found=offset, required="8-byte header"
            )
        length, kind = struct.unpack(">I4s", data[offset : offset + 8])
        end = offset + 8 + length + 4
        if end > len(data):
            raise _unsupported(
                "chunk extends beyond end of data",
                field=kind.decode("latin-1"),
                found=length,
                required=f"<= {len(data) - offset - 12}",
            )
        body = data[offset + 8 : offset + 8 + length]
        (crc,) = struct.unpack(">I", data[end - 4 : end])
        if crc != zlib.crc32(kind + body):
            raise _unsupported(
                "chunk CRC mismatch",
                field=kind.decode("latin-1"),
                found=f"0x{crc:08X}",
                required=f"0x{zlib.crc32(kind + body):08X}",
            )
        out.append((kind, body))
        offset = end
        if kind == b"IEND":
            break
    return out


def _paeth_scalar(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _paeth(a: NDArray[np.int64], b: NDArray[np.int64], c: NDArray[np.int64]) -> NDArray[np.int64]:
    p = a + b - c
    pa, pb, pc = np.abs(p - a), np.abs(p - b), np.abs(p - c)
    return np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))


def _unfilter(raw: bytes, height: int, width: int, bpp: int) -> NDArray[np.uint8]:
    stride = width * bpp
    buf = np.frombuffer(raw, dtype=np.uint8).reshape(height, stride + 1)
    out = np.zeros((height, stride), dtype=np.uint8)
    prev = np.zeros(stride, dtype=np.int64)
    for y in range(height):
        kind = int(buf[y, 0])
        line = buf[y, 1:].astype(np.int64)
        if kind == 0:
            cur = line
        elif kind == 2:
            cur = (line + prev) % 256
        elif kind == 1:
            cur = (np.cumsum(line.reshape(width, bpp), axis=0) % 256).reshape(-1)
        elif kind in (3, 4):
            cur = np.zeros(stride, dtype=np.int64)
            for i in range(stride):  # Sub/Average/Paeth depend on the reconstructed left pixel
                a = cur[i - bpp] if i >= bpp else 0
                if kind == 3:
                    pred = (a + prev[i]) // 2
                else:
                    c = prev[i - bpp] if i >= bpp else 0
                    pred = _paeth_scalar(int(a), int(prev[i]), int(c))
                cur[i] = (line[i] + pred) % 256
        else:
            raise _unsupported("unknown filter type", field="filter", found=kind, required="0..4")
        out[y] = cur.astype(np.uint8)
        prev = cur
    return out


def read_png(data: bytes, limits: PxrLimits) -> NDArray[np.uint8]:
    """Decode an 8-bit RGB/RGBA (opaque) non-interlaced PNG to ``uint8[H, W, 3]``."""
    if not data.startswith(SIGNATURE):
        raise _unsupported(
            "not a PNG file", field="signature", found=data[:8].hex(), required=SIGNATURE.hex()
        )
    chunks = _chunks(data)
    if not chunks or chunks[0][0] != b"IHDR" or len(chunks[0][1]) != 13:
        raise _unsupported(
            "first chunk must be a 13-byte IHDR",
            field="IHDR",
            found=chunks[0][0] if chunks else None,
            required="IHDR",
        )
    width, height, depth, colour, compression, filtering, interlace = struct.unpack(
        ">IIBBBBB", chunks[0][1]
    )
    if width == 0 or height == 0:
        raise _unsupported(
            "zero dimension", field="IHDR", found=f"{width}x{height}", required=">= 1x1"
        )
    if width > limits.max_dimension or height > limits.max_dimension:
        raise _unsupported(
            "dimensions exceed the limit",
            field="IHDR",
            found=f"{width}x{height}",
            required=f"<= {limits.max_dimension}",
        )
    if depth != 8 or colour not in (2, 6):
        raise _unsupported(
            "only 8-bit RGB (2) or RGBA (6) is supported",
            field="IHDR",
            found=f"depth={depth} colour={colour}",
            required="depth 8, colour 2|6",
        )
    if interlace != 0 or compression != 0 or filtering != 0:
        raise _unsupported(
            "interlaced or non-standard PNG",
            field="IHDR",
            found=f"interlace={interlace}",
            required="0",
        )
    bpp = 3 if colour == 2 else 4
    expected = height * (1 + width * bpp)
    stream = b"".join(body for kind, body in chunks if kind == b"IDAT")
    inflater = zlib.decompressobj()
    try:
        raw = inflater.decompress(stream, expected + 1)
    except zlib.error as exc:
        raise _unsupported(
            f"corrupt deflate stream: {exc}",
            field="IDAT",
            found="zlib error",
            required="valid deflate",
        ) from exc
    if len(raw) != expected or inflater.unconsumed_tail:
        raise _unsupported(
            "inflated size does not match the declared image",
            field="IDAT",
            found=f">= {len(raw)}",
            required=expected,
        )
    pixels = _unfilter(raw, height, width, bpp).reshape(height, width, bpp)
    if bpp == 4:
        if not np.all(pixels[:, :, 3] == 255):
            raise _unsupported(
                "transparent pixels are not representable as RGB",
                field="alpha",
                found="alpha < 255",
                required="alpha = 255",
            )
        pixels = pixels[:, :, :3]
    return np.ascontiguousarray(pixels)
