"""T114 - Clopper-Pearson 95% intervals against published reference values."""

from __future__ import annotations

import pytest

from pare.evaluation.uncertainty import SMALL_SAMPLE_N, clopper_pearson


@pytest.mark.parametrize(
    ("x", "n", "low", "high"),
    [
        (1000, 1000, 0.99632, 1.0),  # 0.025 ** (1/1000) = 0.996318...
        (0, 10, 0.0, 0.30850),
        (5, 10, 0.18709, 0.81291),
    ],
)
def test_reference_values(x: int, n: int, low: float, high: float) -> None:
    ci = clopper_pearson(x, n)
    assert ci.method == "clopper_pearson_95"
    assert ci.low == pytest.approx(low, abs=1e-5)
    assert ci.high == pytest.approx(high, abs=1e-5)


def test_small_sample_flag() -> None:
    assert clopper_pearson(5, 10).small_sample
    assert clopper_pearson(SMALL_SAMPLE_N, SMALL_SAMPLE_N).small_sample is False


def test_invalid_counts() -> None:
    with pytest.raises(ValueError):
        clopper_pearson(3, 2)
    with pytest.raises(ValueError):
        clopper_pearson(0, 0)
