"""T021 - segment-mean matcher ``pare-segmean-v1`` and the matcher registry (research R2-007)."""

from __future__ import annotations

import math
import tomllib
from pathlib import Path

import numpy as np
import pytest

from pare.errors import ConfigError
from pare.matching.registry import DEFAULT_PARAMS, get_matcher, matcher_ids
from pare.matching.segmean import segment_means

REPO = Path(__file__).resolve().parents[3]


def test_six_equal_time_segments() -> None:
    # 12 frames -> boundaries floor(s*12/6) = 0,2,4,6,8,10,12; frame t has value t.
    x = np.arange(12, dtype=np.float32)[:, None]
    assert segment_means(x, 6).tolist() == [0.5, 2.5, 4.5, 6.5, 8.5, 10.5]


def test_uneven_length_boundaries() -> None:
    # 15 frames -> boundaries 0,2,5,7,10,12,15.
    x = np.arange(15, dtype=np.float32)[:, None]
    assert segment_means(x, 6).tolist() == [0.5, 3.0, 5.5, 8.0, 10.5, 13.0]


def test_vector_is_segment_major_concatenation() -> None:
    x = np.stack([np.arange(6), 10 * np.arange(6)], axis=1).astype(np.float32)
    assert segment_means(x, 3).tolist() == [0.5, 5.0, 2.5, 25.0, 4.5, 45.0]


def test_euclidean_distance_hand_computed() -> None:
    a = np.zeros((6, 2), dtype=np.float32)
    b = np.ones((12, 2), dtype=np.float32)
    matcher = get_matcher("pare-segmean-v1")
    # 6 segments x 2 dims, each differing by 1 -> sqrt(12).
    assert matcher.pair_distance(a, b) == pytest.approx(math.sqrt(12))


def test_registry_ids_and_params() -> None:
    assert matcher_ids() == ["pare-dtw-slope2-v1", "pare-segmean-v1"]
    dtw = get_matcher("pare-dtw-slope2-v1")
    assert dict(dtw.params) == {
        "band_ratio": 0.25,
        "max_length_ratio": 2.0,
        "steps": "slope2-symmetric",
        "local": "euclidean",
        "normalisation": "n+m",
        "word_score": "min",
        "k": 1,
    }
    assert dict(get_matcher("pare-segmean-v1").params) == {
        "segments": 6,
        "word_score": "min",
        "k": 1,
    }
    assert get_matcher("pare-dtw-slope2-v1", k=3, word_score="kmean").params["k"] == 3


def test_unknown_matcher_or_param_is_refused() -> None:
    with pytest.raises(ConfigError):
        get_matcher("no-such-matcher")
    with pytest.raises(ConfigError):
        get_matcher("pare-segmean-v1", band_ratio=0.3)


@pytest.mark.parametrize("matcher_id", ["pare-dtw-slope2-v1", "pare-segmean-v1"])
def test_config_files_declare_the_registered_defaults(matcher_id: str) -> None:
    raw = tomllib.loads((REPO / "configs" / "matching" / f"{matcher_id}.toml").read_text("utf-8"))
    assert raw["matcher_id"] == matcher_id
    assert raw["params"] == DEFAULT_PARAMS[matcher_id]
