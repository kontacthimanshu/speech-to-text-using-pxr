"""T020 - DTW properties (Hypothesis)."""

from __future__ import annotations

from itertools import pairwise

import numpy as np
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from pare.matching.dtw import band_radius, dtw_align, dtw_distance

FLOATS = st.floats(-50, 50, allow_nan=False, width=32)


def _seq(min_len: int = 1, max_len: int = 24) -> st.SearchStrategy[np.ndarray]:
    return st.integers(min_len, max_len).flatmap(
        lambda n: arrays(np.float32, (n, 3), elements=FLOATS)
    )


@given(_seq())
def test_self_distance_is_zero(a: np.ndarray) -> None:
    got = dtw_distance(a, a)
    assert got is not None and got == (0.0, 0.0)


@given(_seq(), _seq())
def test_symmetric_and_non_negative(a: np.ndarray, b: np.ndarray) -> None:
    ab, ba = dtw_distance(a, b), dtw_distance(b, a)
    assert (ab is None) == (ba is None)
    if ab is not None and ba is not None:
        assert ab == ba
        assert ab[0] >= 0.0 and ab[1] >= 0.0


@given(_seq(), _seq())
def test_path_is_monotone_legal_and_inside_the_band(a: np.ndarray, b: np.ndarray) -> None:
    got = dtw_align(a, b)
    if got is None:
        return
    n, m = len(a), len(b)
    path = got[2]
    assert path[0] == (0, 0) and path[-1] == (n - 1, m - 1)
    for (i0, j0), (i1, j1) in pairwise(path):
        assert (i1 - i0, j1 - j0) in {(1, 1), (0, 1), (1, 0)}
    # Expanded slope steps: never two unit moves in the same direction in a row.
    moves = [(i1 - i0, j1 - j0) for (i0, j0), (i1, j1) in pairwise(path)]
    for first, second in pairwise(moves):
        assert not (first == second and first != (1, 1))
    r = band_radius(n, m, 0.25)
    for i, j in path:
        assert abs(j * (n - 1) - i * (m - 1)) <= r * max(n - 1, m - 1)
