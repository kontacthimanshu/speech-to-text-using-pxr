"""T005 - the reference DTW agrees with hand-computed cases and with brute-force enumeration."""

from __future__ import annotations

import random

import pytest

from _reference.dtw_ref import band_radius, brute_force, dtw_ref


def _col(values: list[float]) -> list[list[float]]:
    return [[v] for v in values]


def test_3x3_hand_computed() -> None:
    # d = [[0,2,3],[1,1,2],[3,1,0]]; r = 1 so only |i-j| <= 1 is allowed.
    # D(1,1) = 0 + 2*1 = 2; D(2,2) = D(1,1) + 2*0 = 2; the slope steps cost more.
    result = dtw_ref(_col([0, 1, 3]), _col([0, 2, 3]))
    assert result is not None
    raw, norm, path = result
    assert raw == 2.0
    assert norm == pytest.approx(2.0 / 6.0)
    assert path == [(0, 0), (1, 1), (2, 2)]


def test_4x6_hand_computed() -> None:
    # Exactly one diagonal and two (1,2) steps reach (3,5); the three orders cost
    # D,H,H = 11; H,D,H = 8; H,H,D = 4 (see the docstring of dtw_ref for the weights).
    result = dtw_ref(_col([0, 2, 4, 6]), _col([0, 1, 2, 3, 4, 6]))
    assert result is not None
    raw, norm, path = result
    assert raw == 4.0
    assert norm == pytest.approx(0.4)
    assert path == [(0, 0), (1, 1), (1, 2), (2, 3), (2, 4), (3, 5)]


def test_band_radius_rule() -> None:
    assert band_radius(3, 3, 0.25) == 1
    assert band_radius(4, 6, 0.25) == 2
    assert band_radius(10, 19, 0.25) == 9


def test_length_ratio_above_two_is_infeasible() -> None:
    assert dtw_ref(_col([0, 1, 2]), _col([0] * 7)) is None
    assert dtw_ref(_col([]), _col([1])) is None


def test_identical_sequences_have_zero_distance() -> None:
    seq = [[1.0, 2.0], [3.0, 0.5], [2.0, 2.0], [0.0, 1.0]]
    result = dtw_ref(seq, seq)
    assert result is not None and result[0] == 0.0
    assert result[2] == [(i, i) for i in range(4)]


@pytest.mark.parametrize("seed", range(25))
def test_matches_brute_force(seed: int) -> None:
    rng = random.Random(seed)
    n, m = rng.randint(2, 7), rng.randint(2, 7)
    a = [[rng.uniform(-3, 3) for _ in range(2)] for _ in range(n)]
    b = [[rng.uniform(-3, 3) for _ in range(2)] for _ in range(m)]
    expected = brute_force(a, b) if max(n, m) <= 2 * min(n, m) else None
    result = dtw_ref(a, b)
    if expected is None:
        assert result is None
    else:
        assert result is not None
        assert result[0] == pytest.approx(expected)
