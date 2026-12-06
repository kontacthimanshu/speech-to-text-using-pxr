"""Matcher registry: ids, declared parameters (``configs/matching/<id>.toml``) and factories."""

from __future__ import annotations

import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any

from pare.errors import ConfigError
from pare.matching.base import Matcher

#: Built-in parameter records; the config files under ``configs/matching`` must declare the same.
DEFAULT_PARAMS: dict[str, dict[str, Any]] = {
    "pare-dtw-slope2-v1": {
        "band_ratio": 0.25,
        "max_length_ratio": 2.0,
        "steps": "slope2-symmetric",
        "local": "euclidean",
        "normalisation": "n+m",
        "word_score": "min",
        "k": 1,
    },
    "pare-segmean-v1": {"segments": 6, "word_score": "min", "k": 1},
}
_CONFIGS = Path(__file__).resolve().parents[3] / "configs" / "matching"


def matcher_ids() -> list[str]:
    return sorted(DEFAULT_PARAMS)


def declared_params(matcher_id: str) -> dict[str, Any]:
    return dict(_declared(matcher_id))


@lru_cache(maxsize=8)
def _declared(matcher_id: str) -> dict[str, Any]:
    if matcher_id not in DEFAULT_PARAMS:
        raise ConfigError(
            "E-CONFIG-INVALID",
            "unknown matcher",
            field="matcher",
            found=matcher_id,
            required=matcher_ids(),
        )
    path = _CONFIGS / f"{matcher_id}.toml"
    if path.is_file():
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
        params: dict[str, Any] = dict(raw.get("params", {}))
        if raw.get("matcher_id") != matcher_id or set(params) != set(DEFAULT_PARAMS[matcher_id]):
            raise ConfigError(
                "E-CONFIG-INVALID",
                "matcher config does not declare the registered parameters",
                field=path.name,
                found=sorted(params),
                required=sorted(DEFAULT_PARAMS[matcher_id]),
            )
        return params
    return dict(DEFAULT_PARAMS[matcher_id])


def get_matcher(matcher_id: str, **overrides: Any) -> Matcher:
    params = declared_params(matcher_id)
    unknown = sorted(set(overrides) - set(params))
    if unknown:
        raise ConfigError(
            "E-CONFIG-INVALID",
            "unknown matcher parameter",
            field="params",
            found=unknown,
            required=sorted(params),
        )
    params.update(overrides)
    if params.get("word_score") not in ("min", "kmean") or int(params.get("k", 1)) < 1:
        raise ConfigError(
            "E-CONFIG-INVALID",
            "word_score must be min or kmean with k >= 1",
            field="params",
            found=f"{params.get('word_score')} k={params.get('k')}",
        )
    if matcher_id == "pare-dtw-slope2-v1":
        from pare.matching.dtw import DtwMatcher

        return DtwMatcher(params)
    from pare.matching.segmean import SegmentMeanMatcher

    return SegmentMeanMatcher(params)
