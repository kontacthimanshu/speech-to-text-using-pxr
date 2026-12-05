"""Canonical PXR1 writer (pxr-format.md §4-§5; byte-identical to cssimg 876c7ce PxrEncoder)."""

from __future__ import annotations

import itertools

import numpy as np
from numpy.typing import NDArray

from pare.errors import PxrRefused, VerificationError
from pare.pxr.native.cost import Plan, Profile, plan_document
from pare.pxr.port import PxrLimits


def _hex(values: NDArray[np.uint32], channels: int) -> list[str]:
    if channels == 3:
        return [f"{int(v) >> 8:06X}" for v in values]
    return [f"{int(v):08X}" for v in values]


def _tokens(plan: Plan) -> list[str]:
    if plan.palette is not None and plan.run_palette_index is not None:
        uniq, inverse = np.unique(plan.run_palette_index, return_inverse=True)
        names = np.array([f"@{int(i)}" for i in uniq], dtype=object)
    else:
        uniq_v, inverse = np.unique(plan.run_values, return_inverse=True)
        names = np.array(_hex(uniq_v, plan.channels), dtype=object)
    tokens: list[str] = names[inverse.reshape(-1)].tolist()
    multi = np.flatnonzero(plan.run_counts > 1)
    counts = plan.run_counts
    for k in multi.tolist():
        value = tokens[k]
        count = int(counts[k])
        tokens[k] = f"*{count}:{value}" if plan.repeat[k] else " ".join([value] * count)
    return tokens


def encode_pxr(
    rgb: NDArray[np.uint8],
    profile: Profile = "readable",
    *,
    allow_palette: bool = True,
    allow_rle: bool = True,
    verify: bool = True,
) -> bytes:
    """Encode ``uint8[H, W, 3|4]`` canonically. ``allow_*=False`` is a measurement-only option."""
    if rgb.ndim != 3 or rgb.shape[2] not in (3, 4) or rgb.dtype != np.uint8:
        raise PxrRefused(
            "E-PXR-ENCODE",
            "matrix must be uint8 with shape (H, W, 3|4)",
            field="matrix",
            found=f"{rgb.dtype}{rgb.shape}",
            required="uint8[H, W, 3|4]",
        )
    height, width, channels = rgb.shape
    if height < 1 or width < 1:
        raise PxrRefused(
            "E-PXR-ENCODE",
            "matrix is empty",
            field="matrix",
            found=f"{width}x{height}",
            required=">= 1x1",
        )
    plan = plan_document(rgb, profile, allow_palette=allow_palette, allow_rle=allow_rle)
    parts = [f"PXR1\n{width},{height}\n{'RGB' if channels == 3 else 'RGBA'}\n"]
    if plan.palette is not None:
        parts.append("P:" + ",".join(_hex(plan.palette, channels)) + "\n")
    tokens = _tokens(plan)
    if profile == "readable":
        row_breaks = [*np.flatnonzero(plan.run_starts % width == 0).tolist(), len(tokens)]
        parts.append("\n".join(" ".join(tokens[a:b]) for a, b in itertools.pairwise(row_breaks)))
    else:
        parts.append(" ".join(tokens))
    document = "".join(parts).encode("ascii")
    if verify:
        from pare.pxr.native.decoder import decode_pxr

        limits = PxrLimits(max_dimension=max(width, height), max_bytes=len(document))
        if not np.array_equal(decode_pxr(document, limits), rgb):
            raise VerificationError("E-VERIFY-MISMATCH", "encoded document does not decode back")
    return document
