"""Conversion size, compression and quantization figures (FR-009, SC-106, data-model §6)."""

from __future__ import annotations

import os
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from pare.pxr.native.cost import plan_document
from pare.quantize import QuantizationStats

PathLike = str | os.PathLike[str]


def aggregate_stats(stats: Iterable[QuantizationStats]) -> QuantizationStats:
    items = list(stats)
    in_range = sum(s.in_range_count for s in items)
    weighted = sum(s.mean_abs_error_db * s.in_range_count for s in items)
    return QuantizationStats(
        in_range_count=in_range,
        below_floor_count=sum(s.below_floor_count for s in items),
        above_ceiling_count=sum(s.above_ceiling_count for s in items),
        max_abs_error_normalized=max((s.max_abs_error_normalized for s in items), default=0.0),
        mean_abs_error_db=weighted / in_range if in_range else 0.0,
    )


@dataclass(frozen=True)
class ConversionMetrics:
    wav_bytes: int
    float_bytes: int
    npy_bytes: int
    pxr_bytes: int
    pxr_literal_only_bytes: int
    compression_ratio_vs_float32: float
    compression_ratio_vs_literal: float
    quantization: QuantizationStats
    encode_ms: float
    verify_ms: float
    total_ms: float


def literal_only_bytes(width: int, height: int) -> int:
    """Size of the same matrix written with neither palette nor repetitions."""
    probe = np.zeros((height, width, 3), dtype=np.uint8)
    return plan_document(probe, "readable", allow_palette=False, allow_rle=False).total_bytes


def measure(record: Any, wav: PathLike) -> ConversionMetrics:
    """Figures for one succeeded :class:`~pare.pipeline.ConversionRecord`."""
    pxr_bytes = Path(record.pxr_path).stat().st_size
    n_frames = int(record.n_frames)
    float_bytes = 80 * n_frames * 4
    literal = literal_only_bytes(n_frames, 80)
    timings = record.timings_ms
    return ConversionMetrics(
        wav_bytes=Path(wav).stat().st_size,
        float_bytes=float_bytes,
        npy_bytes=Path(record.npy_path).stat().st_size,
        pxr_bytes=pxr_bytes,
        pxr_literal_only_bytes=literal,
        compression_ratio_vs_float32=float_bytes / pxr_bytes,
        compression_ratio_vs_literal=literal / pxr_bytes,
        quantization=record.quantization,
        encode_ms=float(timings.get("encode", 0.0)),
        verify_ms=float(timings.get("verify", 0.0)),
        total_ms=float(sum(timings.values())),
    )
