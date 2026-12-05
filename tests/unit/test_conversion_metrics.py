"""T051 - conversion size, compression and quantization aggregation (FR-009, SC-106)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.evaluation.conversion_metrics import ConversionMetrics, aggregate_stats, measure
from pare.pipeline import convert
from pare.pxr.native.writer import encode_pxr
from pare.quantize import QuantizationStats

SIGNALS = Path(__file__).resolve().parents[2] / "fixtures" / "signals"


def _stats(i: int, b: int, a: int, err: float, mae: float) -> QuantizationStats:
    return QuantizationStats(
        in_range_count=i,
        below_floor_count=b,
        above_ceiling_count=a,
        max_abs_error_normalized=err,
        mean_abs_error_db=mae,
    )


def test_aggregate_stats() -> None:
    total = aggregate_stats([_stats(10, 2, 1, 0.001, 0.1), _stats(30, 0, 0, 0.0019, 0.2)])
    assert (total.in_range_count, total.below_floor_count, total.above_ceiling_count) == (40, 2, 1)
    assert total.max_abs_error_normalized == pytest.approx(0.0019)
    assert total.mean_abs_error_db == pytest.approx((10 * 0.1 + 30 * 0.2) / 40)


def test_measure_sizes_and_ratios(tmp_path: Path, make_config: Any) -> None:
    wav = SIGNALS / "tone-1000hz-1s.wav"
    rec = convert(wav, tmp_path / "out", make_config())
    m = measure(rec, wav)
    assert isinstance(m, ConversionMetrics)
    assert m.wav_bytes == wav.stat().st_size
    assert m.float_bytes == 80 * 99 * 4
    assert m.npy_bytes == Path(rec.npy_path).stat().st_size
    assert m.pxr_bytes == Path(rec.pxr_path).stat().st_size
    gray = np.load(rec.npy_path)  # shape only
    literal = encode_pxr(
        np.zeros((gray.shape[0], gray.shape[1], 3), dtype=np.uint8) + 1,
        allow_palette=False,
        allow_rle=False,
    )
    assert m.pxr_literal_only_bytes == len(literal)  # literal-only size depends only on shape
    assert m.compression_ratio_vs_float32 == pytest.approx(m.float_bytes / m.pxr_bytes)
    assert m.compression_ratio_vs_literal == pytest.approx(m.pxr_literal_only_bytes / m.pxr_bytes)
    assert m.encode_ms >= 0 and m.verify_ms >= 0
    assert (
        m.quantization.in_range_count
        + m.quantization.below_floor_count
        + m.quantization.above_ceiling_count
        == 80 * 99
    )


def test_literal_only_writer_option() -> None:
    rgb = np.zeros((2, 4, 3), dtype=np.uint8)
    assert encode_pxr(rgb, allow_palette=False, allow_rle=False) == (
        b"PXR1\n4,2\nRGB\n000000 000000 000000 000000\n000000 000000 000000 000000"
    )
