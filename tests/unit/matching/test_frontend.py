"""T008 - matching frontend ``pare-frontend-v1`` (research R2-006, data-model §4).

Expected spans are written down from the construction of each synthetic matrix, never computed
with the frontend.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from pare.features.config import GrayscaleMapping
from pare.matching.frontend import DEFAULT_FRONTEND, FeatureMatrix, FrontendConfig, prepare

N_MELS = 80


def _matrix(levels: list[tuple[int, float]], floor: float = -100.0) -> np.ndarray:
    """Frames of constant band level: ``levels`` = [(n_frames, dB), ...] in time order."""
    cols = [np.full((N_MELS, n), db) for n, db in levels]
    m = np.concatenate(cols, axis=1) if cols else np.zeros((N_MELS, 0))
    return np.maximum(m, floor).astype(np.float32)


def _fm(db: np.ndarray) -> FeatureMatrix:
    return FeatureMatrix(db=db, frame_hop_s=0.01, representation="test")


def test_default_config_matches_research() -> None:
    cfg = DEFAULT_FRONTEND
    assert cfg.frontend_id == "pare-frontend-v1"
    assert (cfg.endpoint_rel_db, cfg.endpoint_gap_frames) == (35.0, 5)
    assert (cfg.min_speech_frames, cfg.min_span_frames) == (5, 15)
    assert cfg.silence_floor_db == -70.0
    assert cfg.mean_normalise is True


def test_endpoint_trims_leading_and_trailing_silence() -> None:
    db = _matrix([(10, -100.0), (30, -20.0), (12, -100.0)])
    out = prepare(_fm(db))
    assert out.status == "ok"
    assert out.span == (10, 40)
    assert out.features.shape == (30, N_MELS)
    assert out.features.dtype == np.float32


def test_frames_within_35_db_of_peak_are_speech() -> None:
    # Peak -10 dB; -44 dB is within 35 dB (kept), -46 dB is not (trimmed).
    db = _matrix([(5, -46.0), (6, -44.0), (20, -10.0), (6, -44.0), (5, -46.0)])
    assert prepare(_fm(db)).span == (5, 37)


def test_gap_under_5_frames_is_closed_and_span_covers_both_parts() -> None:
    db = _matrix([(3, -100.0), (20, -20.0), (4, -100.0), (20, -20.0), (3, -100.0)])
    out = prepare(_fm(db))
    assert out.span == (3, 47)


def test_gap_of_5_frames_separates_segments_but_both_stay_in_span() -> None:
    db = _matrix([(3, -100.0), (20, -20.0), (5, -100.0), (20, -20.0), (3, -100.0)])
    out = prepare(_fm(db))
    assert out.span == (3, 48)


def test_isolated_click_shorter_than_5_frames_is_not_speech() -> None:
    db = _matrix([(3, -20.0), (10, -100.0), (20, -20.0), (10, -100.0)])
    out = prepare(_fm(db))
    assert out.span == (13, 33)


def test_loudest_frame_below_minus_70_db_is_no_speech() -> None:
    out = prepare(_fm(_matrix([(40, -75.0)])))
    assert out.status == "no_speech"
    assert out.features.shape == (0, N_MELS)


def test_fewer_than_5_speech_frames_is_no_speech() -> None:
    out = prepare(_fm(_matrix([(10, -100.0), (4, -20.0), (10, -100.0)])))
    assert out.status == "no_speech"


def test_span_under_15_frames_is_too_short() -> None:
    out = prepare(_fm(_matrix([(10, -100.0), (14, -20.0), (10, -100.0)])))
    assert out.status == "too_short"
    assert out.span == (10, 24)
    edge = prepare(_fm(_matrix([(10, -100.0), (15, -20.0), (10, -100.0)])))
    assert edge.status == "ok"


def test_mean_normalisation_gives_zero_band_mean_over_span() -> None:
    rng = np.random.default_rng(3)
    db = _matrix([(8, -100.0), (30, -20.0), (8, -100.0)])
    db[:, 8:38] += rng.normal(0, 3, size=(N_MELS, 30)).astype(np.float32)
    out = prepare(_fm(db))
    np.testing.assert_allclose(out.features.mean(axis=0), 0.0, atol=1e-4)
    raw = prepare(_fm(db), FrontendConfig(mean_normalise=False))
    np.testing.assert_allclose(raw.features, db[:, out.span[0] : out.span[1]].T, atol=1e-6)


def test_pxr_input_is_dequantised_through_the_sidecar_mapping(decoded_gray: Any) -> None:
    gray = np.zeros((N_MELS, 50), dtype=np.uint8)
    gray[:, 10:40] = 200
    gray[5, 20] = 255
    decoded = decoded_gray(gray)
    out = prepare(decoded, FrontendConfig(mean_normalise=False))
    mapping: GrayscaleMapping = decoded.sidecar.mapping
    # Independent: dB = db_min + (db_max - db_min) * v / (levels - 1), documented mapping formula.
    expected = mapping.db_min + (mapping.db_max - mapping.db_min) * gray / (mapping.levels - 1)
    assert out.span == (10, 40)
    np.testing.assert_allclose(out.features, expected[:, 10:40].T, atol=1e-4)
    assert out.frame_hop_s == pytest.approx(0.01)
    assert "timing_unknown" not in out.flags


def test_pxr_without_sidecar_is_flagged_timing_unknown(write_gray_pxr: Any) -> None:
    from pare.pxr.acoustic import read_acoustic_pxr
    from pare.pxr.port import PxrLimits

    gray = np.zeros((N_MELS, 40), dtype=np.uint8)
    gray[:, 5:30] = 180
    pxr, _ = write_gray_pxr(gray)
    out = prepare(read_acoustic_pxr(pxr, None, PxrLimits()))
    assert out.frame_hop_s is None
    assert "timing_unknown" in out.flags
    assert out.span == (5, 30)


def test_prepare_refuses_raw_arrays() -> None:
    with pytest.raises(TypeError):
        prepare(np.zeros((N_MELS, 20)))  # type: ignore[arg-type]


def test_prepare_is_deterministic() -> None:
    db = _matrix([(5, -100.0), (25, -30.0), (5, -100.0)])
    a, b = prepare(_fm(db)), prepare(_fm(db))
    assert a.span == b.span and np.array_equal(a.features, b.features)
