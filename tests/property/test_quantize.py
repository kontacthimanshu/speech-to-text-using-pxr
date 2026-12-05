"""T034 - fixed grayscale mapping bounds (SC-106, research R-006)."""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from pare.errors import QuantizeRefused
from pare.features import REFERENCE_CONFIG
from pare.quantize import from_gray, to_gray

MAP = REFERENCE_CONFIG.quantization
finite = st.floats(min_value=-150.0, max_value=30.0, allow_nan=False, allow_infinity=False)


@given(arrays(np.float64, st.tuples(st.integers(1, 6), st.integers(1, 40)), elements=finite))
def test_bound_and_saturation_counts(db: np.ndarray) -> None:
    v, stats = to_gray(db, MAP)
    assert v.dtype == np.uint8 and v.shape == db.shape
    inside = (db >= -100.0) & (db <= 0.0)
    err = np.abs(v[inside] / 255.0 - (db[inside] + 100.0) / 100.0)
    assert np.all(err <= 0.5 / 255 + 1e-12)
    assert stats.in_range_count == int(inside.sum())
    assert stats.below_floor_count == int((db < -100.0).sum())
    assert stats.above_ceiling_count == int((db > 0.0).sum())
    assert np.all(v[db < -100.0] == 0) and np.all(v[db > 0.0] == 255)
    back = from_gray(v, MAP)
    assert back.dtype == np.float32
    assert np.all(np.abs(back[inside] - db[inside]) <= 100 / 510 + 1e-4)


def test_half_steps_round_half_even() -> None:
    # 255*(dB+100)/100 = k + 0.5  <=>  dB = (k + 0.5)*100/255 - 100; choose exact binary values
    v, _ = to_gray(np.array([[-100.0, 0.0, -50.0]]), MAP)
    assert v.tolist() == [[0, 255, 128]]  # 127.5 -> 128 (even)
    scaled = np.array([0.5, 1.5, 2.5, 3.5])
    db = scaled * 100.0 / 255.0 - 100.0
    v2, _ = to_gray(db.reshape(1, -1), MAP)
    expected = np.round(255.0 * (db + 100.0) / 100.0)
    assert v2[0].tolist() == expected.astype(int).tolist()


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_non_finite_refused(bad: float) -> None:
    with pytest.raises(QuantizeRefused) as info:
        to_gray(np.array([[0.0, bad]]), MAP)
    assert info.value.code == "E-QUANT-NONFINITE"


def test_inverse_formula() -> None:
    v = np.arange(256, dtype=np.uint8).reshape(1, -1)
    np.testing.assert_allclose(
        from_gray(v, MAP)[0], 100.0 * np.arange(256) / 255.0 - 100.0, rtol=0, atol=1e-5
    )
