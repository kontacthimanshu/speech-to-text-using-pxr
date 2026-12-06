"""T019 - ``pare-dtw-slope2-v1`` against the independent reference DTW (research R2-007)."""

from __future__ import annotations

import numpy as np
import pytest

from _reference.dtw_ref import band_radius as ref_radius
from _reference.dtw_ref import dtw_ref
from pare.errors import RecognitionRefused
from pare.matching.dtw import band_radius, batch_dtw, dtw_align, dtw_distance


def _rand(rng: np.random.Generator, n: int, d: int = 4) -> np.ndarray:
    return rng.normal(0, 2, size=(n, d)).astype(np.float32)


@pytest.mark.parametrize("seed", range(200))
def test_pairwise_cost_and_path_equal_reference(seed: int) -> None:
    rng = np.random.default_rng(seed)
    n, m = int(rng.integers(1, 15)), int(rng.integers(1, 15))
    a, b = _rand(rng, n), _rand(rng, m)
    expected = dtw_ref(a.astype(float).tolist(), b.astype(float).tolist())
    got = dtw_align(a, b)
    if expected is None:
        assert got is None
        assert dtw_distance(a, b) is None
        return
    assert got is not None
    raw, norm, path = got
    assert raw == pytest.approx(expected[0], rel=1e-12, abs=1e-12)
    assert norm == pytest.approx(expected[1], rel=1e-12, abs=1e-12)
    assert path == expected[2]
    distance = dtw_distance(a, b)
    assert distance is not None and distance == pytest.approx((raw, norm), rel=1e-12)


def test_batch_equals_reference_on_varied_lengths() -> None:
    rng = np.random.default_rng(7)
    query = _rand(rng, 12, 6)
    templates = [_rand(rng, int(m), 6) for m in rng.integers(4, 30, size=40)]
    raw, norm = batch_dtw(query, templates)
    for k, t in enumerate(templates):
        expected = dtw_ref(query.astype(float).tolist(), t.astype(float).tolist())
        if expected is None:
            assert np.isinf(raw[k]) and np.isinf(norm[k])
        else:
            assert raw[k] == pytest.approx(expected[0], rel=1e-7)
            assert norm[k] == pytest.approx(expected[1], rel=1e-7)


def test_hand_computed_4x6() -> None:
    a = np.array([[0], [2], [4], [6]], dtype=np.float32)
    b = np.array([[0], [1], [2], [3], [4], [6]], dtype=np.float32)
    got = dtw_align(a, b)
    assert got is not None
    assert got[0] == 4.0 and got[1] == pytest.approx(0.4)
    assert got[2] == [(0, 0), (1, 1), (1, 2), (2, 3), (2, 4), (3, 5)]
    raw, _ = batch_dtw(a, [b])
    assert raw[0] == pytest.approx(4.0, abs=1e-6)


def test_length_ratio_above_two_is_infeasible() -> None:
    a = np.zeros((5, 3), dtype=np.float32)
    assert dtw_distance(a, np.zeros((11, 3), dtype=np.float32)) is None
    # Both ends anchored with slope <= 2: 5 frames reach at most 2*(5-1)+1 = 9 template frames.
    assert dtw_distance(a, np.zeros((9, 3), dtype=np.float32)) is not None
    assert dtw_distance(a, np.zeros((10, 3), dtype=np.float32)) is None
    raw, _ = batch_dtw(a, [np.zeros((11, 3), dtype=np.float32)])
    assert np.isinf(raw[0])


@pytest.mark.parametrize(("n", "m"), [(3, 3), (4, 6), (10, 19), (40, 41), (100, 60)])
def test_band_radius_formula(n: int, m: int) -> None:
    assert band_radius(n, m, 0.25) == ref_radius(n, m, 0.25)
    assert band_radius(n, m, 0.25) == max(-(-n // 4) if n >= m else -(-m // 4), abs(n - m))


@pytest.mark.parametrize("chunk", [1, 3, 7, 64])
def test_chunking_gives_identical_results(chunk: int) -> None:
    rng = np.random.default_rng(11)
    query = _rand(rng, 20, 8)
    templates = [_rand(rng, int(m), 8) for m in rng.integers(10, 40, size=25)]
    whole = batch_dtw(query, templates)
    parts = batch_dtw(query, templates, chunk_templates=chunk)
    assert np.array_equal(whole[0], parts[0]) and np.array_equal(whole[1], parts[1])


def test_dtw_cell_limit_is_enforced_before_work() -> None:
    query = np.zeros((20, 4), dtype=np.float32)
    templates = [np.zeros((25, 4), dtype=np.float32)] * 4  # 20 x 100 = 2000 cells
    batch_dtw(query, templates, max_cells=2000)
    with pytest.raises(RecognitionRefused) as err:
        batch_dtw(query, templates, max_cells=1999)
    assert err.value.code == "E-LIMIT-DTW"


def test_identical_sequences_give_zero_and_the_diagonal() -> None:
    a = np.random.default_rng(1).normal(size=(9, 5)).astype(np.float32)
    got = dtw_align(a, a)
    assert got is not None and got[0] == 0.0
    assert got[2] == [(i, i) for i in range(9)]
