"""Analytic byte costs and canonical encoding decisions (cssimg D-008/D-009, PxrCostModel).

* literal = 6 (RGB) / 8 (RGBA); reference ``@i`` = 1 + digits(i);
* repetition ``*n:v`` = 1 + digits(n) + 1 + cost(v); spelled = n·cost(v) + (n − 1);
  a repetition is used only when strictly smaller (ties spell);
* palette line = 2 + E·literal + (E − 1) + 1; a palette is used only when pixel data with
  references plus the palette line is strictly smaller than literal pixel data; entries ordered by
  descending frequency then packed (R, G, B, A).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

Profile = Literal["readable", "compact"]
SEPARATOR = 1


def digits(values: NDArray[np.int64]) -> NDArray[np.int64]:
    out = np.ones_like(values)
    threshold = 10
    while threshold <= 10**18:
        out += values >= threshold
        threshold *= 10
    return out


def literal_cost(channels: int) -> int:
    return 6 if channels == 3 else 8


def palette_line_cost(entries: int, literal: int) -> int:
    return 2 + entries * literal + (entries - 1) + 1


def header_cost(width: int, height: int, channels: int) -> int:
    return len(f"PXR1\n{width},{height}\n{'RGB' if channels == 3 else 'RGBA'}\n")


def repetition_cost(counts: NDArray[np.int64], value_cost: NDArray[np.int64]) -> NDArray[np.int64]:
    return 2 + digits(counts) + value_cost


def spelled_cost(counts: NDArray[np.int64], value_cost: NDArray[np.int64]) -> NDArray[np.int64]:
    return counts * value_cost + (counts - 1) * SEPARATOR


def pack(rgb: NDArray[np.uint8]) -> NDArray[np.uint32]:
    """(H, W, 3|4) -> packed RGBA uint32 per cell (alpha 255 for RGB)."""
    a = rgb.astype(np.uint32)
    alpha = a[:, :, 3] if rgb.shape[2] == 4 else np.uint32(0xFF)
    return np.asarray(
        (a[:, :, 0] << 24) | (a[:, :, 1] << 16) | (a[:, :, 2] << 8) | alpha, dtype=np.uint32
    )


@dataclass(frozen=True)
class Plan:
    width: int
    height: int
    channels: int
    run_starts: NDArray[np.int64]
    run_counts: NDArray[np.int64]
    run_values: NDArray[np.uint32]
    palette: NDArray[np.uint32] | None
    run_palette_index: NDArray[np.int64] | None
    repeat: NDArray[np.bool_]
    total_bytes: int


def plan_document(
    rgb: NDArray[np.uint8],
    profile: Profile = "readable",
    *,
    allow_palette: bool = True,
    allow_rle: bool = True,
) -> Plan:
    height, width, channels = rgb.shape
    flat = pack(rgb).reshape(-1)
    n = flat.size
    change = np.ones(n, dtype=bool)
    change[1:] = flat[1:] != flat[:-1]
    if profile == "readable":
        change[::width] = True
    starts = np.flatnonzero(change).astype(np.int64)
    counts = np.diff(np.append(starts, n)).astype(np.int64)
    values = flat[starts]
    literal = literal_cost(channels)

    def runs_cost(value_cost: NDArray[np.int64]) -> tuple[int, NDArray[np.bool_]]:
        rep = repetition_cost(counts, value_cost)
        spelled = spelled_cost(counts, value_cost)
        use = (rep < spelled) if allow_rle else np.zeros(counts.size, dtype=bool)
        return int(np.where(use, rep, spelled).sum()), use

    lit_total, lit_repeat = runs_cost(np.full(counts.size, literal, dtype=np.int64))
    palette = palette_index = None
    repeat = lit_repeat
    data_total = lit_total
    if allow_palette:
        uniq, inverse, freq = np.unique(flat, return_inverse=True, return_counts=True)
        max_entries = max(1, (n * (literal - 2) - 2) // (literal + 1))
        if uniq.size <= max_entries:
            order = np.lexsort((uniq, -freq.astype(np.int64)))
            position = np.empty(uniq.size, dtype=np.int64)
            position[order] = np.arange(uniq.size)
            run_index = position[inverse.reshape(-1)[starts]]
            ref_total, ref_repeat = runs_cost(1 + digits(run_index))
            if ref_total + palette_line_cost(uniq.size, literal) < lit_total:
                palette = uniq[order]
                palette_index = run_index
                repeat = ref_repeat
                data_total = ref_total + palette_line_cost(uniq.size, literal)
    total = header_cost(width, height, channels) + data_total + (counts.size - 1) * SEPARATOR
    return Plan(
        width, height, channels, starts, counts, values, palette, palette_index, repeat, total
    )


def document_cost(rgb: NDArray[np.uint8], profile: Profile = "readable") -> int:
    """Exact byte length of the canonical document for ``rgb`` (cost model, no string building)."""
    return plan_document(rgb, profile).total_bytes
