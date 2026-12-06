"""Matcher interface and shared types (data-model §4, contracts/python-api.md ``pare.matching``)."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import Protocol, runtime_checkable

import numpy as np
from numpy.typing import NDArray

from pare.dictionary.format import LoadedDictionary, TemplateEntry
from pare.features import load_feature_config
from pare.features.config import GrayscaleMapping
from pare.matching.frontend import DEFAULT_FRONTEND, FrontendConfig, PreparedUtterance, prepare_db
from pare.quantize import from_gray


@dataclass(frozen=True)
class TemplateScore:
    template_id: str
    word_id: str
    distance_raw: float
    distance_norm: float
    feasible: bool


@dataclass(frozen=True)
class WordScore:
    word_id: str
    distance_raw: float
    distance_norm: float
    best_template_id: str


@dataclass(frozen=True)
class AlignmentPath:
    """Unit-step path over the trimmed spans; frames are absolute input frame indices."""

    pairs: list[tuple[int, int]]
    query_frames: tuple[int, int]
    template_frames: tuple[int, int]
    seconds: list[tuple[float, float]] | None

    def to_dict(self) -> dict[str, object]:
        return {
            "pairs": [list(p) for p in self.pairs],
            "query_frames": list(self.query_frames),
            "template_frames": list(self.template_frames),
            "seconds": [list(s) for s in self.seconds] if self.seconds is not None else None,
        }


def alignment_from_path(
    pairs: Sequence[tuple[int, int]],
    query: PreparedUtterance,
    template: PreparedUtterance,
) -> AlignmentPath:
    seconds = None
    if query.frame_hop_s is not None and template.frame_hop_s is not None:
        qh, th = query.frame_hop_s, template.frame_hop_s
        seconds = [
            (round((query.span[0] + i) * qh, 6), round((template.span[0] + j) * th, 6))
            for i, j in pairs
        ]
    return AlignmentPath(list(pairs), query.span, template.span, seconds)


@dataclass(frozen=True)
class PreparedDictionary:
    """A loaded dictionary with every template passed through the frontend once."""

    dictionary: LoadedDictionary
    frontend: FrontendConfig
    utterances: tuple[PreparedUtterance, ...]

    @property
    def templates(self) -> list[TemplateEntry]:
        return self.dictionary.templates

    @cached_property
    def by_id(self) -> dict[str, int]:
        return {t.template_id: k for k, t in enumerate(self.dictionary.templates)}

    def utterance(self, template_id: str) -> PreparedUtterance:
        return self.utterances[self.by_id[template_id]]


_PREPARED: dict[tuple[str, str], PreparedDictionary] = {}


def template_mapping(dictionary: LoadedDictionary) -> GrayscaleMapping:
    cfg = load_feature_config(dictionary.header.feature_config_id)
    return cfg.quantization


def template_hop_s(dictionary: LoadedDictionary) -> float:
    cfg = load_feature_config(dictionary.header.feature_config_id)
    return cfg.hop_length / cfg.sample_rate_hz


def prepare_dictionary(
    dictionary: LoadedDictionary, frontend: FrontendConfig = DEFAULT_FRONTEND
) -> PreparedDictionary:
    """Dequantise, endpoint and normalise every template (cached per dictionary and frontend)."""
    key = (dictionary.header.content_sha256, frontend.model_dump_json())
    cached = _PREPARED.get(key)
    if cached is not None and cached.dictionary.path == dictionary.path:
        return cached
    mapping = template_mapping(dictionary)
    hop = template_hop_s(dictionary)
    utterances = tuple(
        prepare_db(from_gray(dictionary.matrix(t.template_id), mapping), frontend, frame_hop_s=hop)
        for t in dictionary.templates
    )
    prepared = PreparedDictionary(dictionary, frontend, utterances)
    _PREPARED.clear()  # keep at most one prepared dictionary in memory
    _PREPARED[key] = prepared
    return prepared


def aggregate_words(
    scores: Iterable[TemplateScore], *, word_score: str = "min", k: int = 1
) -> list[WordScore]:
    """Per-word score over feasible templates, sorted by ``(distance_norm, word_id)``."""
    per_word: dict[str, list[TemplateScore]] = {}
    for s in scores:
        if s.feasible and math.isfinite(s.distance_norm):
            per_word.setdefault(s.word_id, []).append(s)
    words: list[WordScore] = []
    for word, items in per_word.items():
        items.sort(key=lambda s: (s.distance_norm, s.template_id))
        best = items[0]
        if word_score == "min" or k <= 1:
            norm, raw = best.distance_norm, best.distance_raw
        else:
            top = items[:k]
            norm = float(np.mean([s.distance_norm for s in top]))
            raw = float(np.mean([s.distance_raw for s in top]))
        words.append(WordScore(word, raw, norm, best.template_id))
    words.sort(key=lambda w: (w.distance_norm, w.word_id))
    return words


@runtime_checkable
class Matcher(Protocol):
    @property
    def matcher_id(self) -> str: ...

    @property
    def version(self) -> str: ...

    @property
    def params(self) -> Mapping[str, object]: ...

    def score(
        self,
        query: PreparedUtterance,
        dictionary: PreparedDictionary,
        *,
        max_cells: int | None = None,
    ) -> list[TemplateScore]: ...

    def align(
        self, query: PreparedUtterance, template: PreparedUtterance
    ) -> AlignmentPath | None: ...

    def pair_distance(self, a: NDArray[np.floating], b: NDArray[np.floating]) -> float | None: ...
