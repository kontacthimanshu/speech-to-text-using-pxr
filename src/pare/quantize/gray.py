"""Fixed log-power to grayscale mapping ``pare-gray-fixed-v1`` (research R-006)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from pare.errors import QuantizeRefused
from pare.features.config import GrayscaleMapping
from pare.features.logmel import FloatLogMel


@dataclass(frozen=True)
class QuantizationStats:
    in_range_count: int
    below_floor_count: int
    above_ceiling_count: int
    max_abs_error_normalized: float
    mean_abs_error_db: float


def to_gray(
    m: FloatLogMel | NDArray[np.floating], mapping: GrayscaleMapping
) -> tuple[NDArray[np.uint8], QuantizationStats]:
    """``v = round_half_even((levels-1) * (clip(dB) - db_min) / (db_max - db_min))``."""
    db = np.asarray(m.db if isinstance(m, FloatLogMel) else m, dtype=np.float64)
    if not np.all(np.isfinite(db)):
        bad = int(np.flatnonzero(~np.isfinite(db.reshape(-1)))[0])
        raise QuantizeRefused(
            "E-QUANT-NONFINITE",
            "log-Mel matrix contains NaN or Inf",
            field="db",
            found=f"element {bad}",
            required="finite values",
        )
    span = mapping.db_max - mapping.db_min
    top = mapping.levels - 1
    below = db < mapping.db_min
    above = db > mapping.db_max
    inside = ~(below | above)
    exact = top * (np.clip(db, mapping.db_min, mapping.db_max) - mapping.db_min) / span
    v = np.rint(exact).astype(np.uint8)
    if inside.any():
        normalized_err = np.abs(v[inside] / top - (db[inside] - mapping.db_min) / span)
        db_err = np.abs(mapping.db_min + span * v[inside] / top - db[inside])
        max_err, mean_err = float(normalized_err.max()), float(db_err.mean())
    else:
        max_err = mean_err = 0.0
    stats = QuantizationStats(
        in_range_count=int(inside.sum()),
        below_floor_count=int(below.sum()),
        above_ceiling_count=int(above.sum()),
        max_abs_error_normalized=max_err,
        mean_abs_error_db=mean_err,
    )
    return v, stats


def from_gray(v: NDArray[np.uint8], mapping: GrayscaleMapping) -> NDArray[np.float32]:
    """Inverse ``dB = db_min + (db_max - db_min) * v / (levels - 1)``."""
    span = mapping.db_max - mapping.db_min
    db = mapping.db_min + span * np.asarray(v, dtype=np.float64) / (mapping.levels - 1)
    return db.astype(np.float32)
