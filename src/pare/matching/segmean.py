"""Segment-mean matcher ``pare-segmean-v1`` (research R2-007).

The trimmed, normalised utterance is cut into ``segments`` equal-time segments with boundaries
``floor(s · T / segments)``; the concatenated segment means (segment-major) form one vector, and
the distance is Euclidean (``distance_raw == distance_norm``). The decision rule is
nearest-template. Alignment is the proportional (linear) mapping of query to template frames.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

import numpy as np
from numpy.typing import NDArray

from pare.matching.base import (
    AlignmentPath,
    PreparedDictionary,
    TemplateScore,
    alignment_from_path,
)
from pare.matching.frontend import PreparedUtterance


def segment_means(features: NDArray[np.floating], segments: int) -> NDArray[np.float64]:
    x = np.asarray(features, np.float64)
    t = x.shape[0]
    bounds = [(s * t) // segments for s in range(segments + 1)]
    means = [x[bounds[s] : max(bounds[s + 1], bounds[s] + 1)].mean(axis=0) for s in range(segments)]
    out: NDArray[np.float64] = np.concatenate(means)
    return out


def linear_path(n: int, m: int) -> list[tuple[int, int]]:
    """Unit-step path from (0,0) to (n-1,m-1) staying closest to the straight line."""
    path = [(0, 0)]
    i = j = 0
    while (i, j) != (n - 1, m - 1):
        options = []
        for di, dj in ((1, 1), (1, 0), (0, 1)):
            ni, nj = i + di, j + dj
            if ni <= n - 1 and nj <= m - 1:
                deviation = abs(nj * (n - 1) - ni * (m - 1))
                options.append((deviation, (di, dj) != (1, 1), ni, nj))
        _, _, i, j = min(options)
        path.append((i, j))
    return path


class SegmentMeanMatcher:
    matcher_id = "pare-segmean-v1"
    version = "1"

    def __init__(self, params: Mapping[str, Any]) -> None:
        self.params = dict(params)
        self.segments = int(self.params["segments"])

    def _vector(self, features: NDArray[np.floating]) -> NDArray[np.float64]:
        return segment_means(features, self.segments)

    def pair_distance(self, a: NDArray[np.floating], b: NDArray[np.floating]) -> float | None:
        if len(a) == 0 or len(b) == 0:
            return None
        return float(np.linalg.norm(self._vector(a) - self._vector(b)))

    def score(
        self,
        query: PreparedUtterance,
        dictionary: PreparedDictionary,
        *,
        max_cells: int | None = None,
    ) -> list[TemplateScore]:
        out = []
        qv = self._vector(query.features) if query.n_frames else np.zeros(0)
        for entry, utt in zip(dictionary.templates, dictionary.utterances, strict=True):
            ok = bool(query.n_frames) and utt.status == "ok" and utt.n_frames > 0
            dist = float(np.linalg.norm(qv - self._vector(utt.features))) if ok else math.inf
            out.append(TemplateScore(entry.template_id, entry.word_id, dist, dist, ok))
        return out

    def align(self, query: PreparedUtterance, template: PreparedUtterance) -> AlignmentPath | None:
        if not query.n_frames or not template.n_frames:
            return None
        return alignment_from_path(linear_path(query.n_frames, template.n_frames), query, template)
