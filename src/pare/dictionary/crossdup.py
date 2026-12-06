"""Cross-word near-duplicate check (data-model §3, task T054).

The threshold is relative to the dictionary itself: q is the 1st percentile of normalised DTW
distances over all same-word template pairs, and a pair of templates of *different* words is a
near-duplicate when its normalised DTW distance is below ``dup_ratio`` x q (``dup_ratio = 0.5``).
Cross-word candidates are pre-filtered by segment-mean distance: only pairs closer than the 1st
percentile of same-word segment-mean distances are confirmed with DTW. Deterministic throughout.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray

from pare.features import AcousticFeatureConfig
from pare.matching.dtw import batch_dtw
from pare.matching.frontend import DEFAULT_FRONTEND, PreparedUtterance, prepare_db
from pare.matching.segmean import segment_means
from pare.quantize import from_gray

DUP_RATIO = 0.5
QUANTILE = 0.01
SEGMENTS = 6


@dataclass
class CrossDupReport:
    q: float | None
    threshold: float | None
    prefilter_bound: float | None
    n_same_word_pairs: int
    n_candidates: int
    duplicates: list[dict[str, Any]] = field(default_factory=list)
    dup_ratio: float = DUP_RATIO
    quantile: float = QUANTILE

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": "dup_ratio x quantile(same-word normalised DTW)",
            "quantile": self.quantile,
            "dup_ratio": self.dup_ratio,
            "q": self.q,
            "threshold": self.threshold,
            "prefilter": "segment-mean distance below its same-word 1st percentile",
            "prefilter_bound": self.prefilter_bound,
            "n_same_word_pairs": self.n_same_word_pairs,
            "n_candidates": self.n_candidates,
            "duplicates": self.duplicates,
        }


def _prepare(gray: NDArray[np.uint8], cfg: AcousticFeatureConfig) -> PreparedUtterance:
    hop = cfg.hop_length / cfg.sample_rate_hz
    return prepare_db(from_gray(gray, cfg.quantization), DEFAULT_FRONTEND, frame_hop_s=hop)


def _quantile(values: Sequence[float], q: float) -> float | None:
    finite = np.array([v for v in values if np.isfinite(v)], dtype=np.float64)
    return float(np.quantile(finite, q)) if finite.size else None


def check_cross_duplicates(
    items: Sequence[tuple[str, str, NDArray[np.uint8]]],
    cfg: AcousticFeatureConfig,
    *,
    dup_ratio: float = DUP_RATIO,
    quantile: float = QUANTILE,
) -> CrossDupReport:
    """``items`` = ``(template_id, word_id, gray)`` sorted by template id."""
    prepared = [(tid, word, _prepare(gray, cfg)) for tid, word, gray in items]
    usable = [(tid, w, u) for tid, w, u in prepared if u.status == "ok" and u.n_frames > 0]
    by_word: dict[str, list[int]] = {}
    for k, (_, w, _) in enumerate(usable):
        by_word.setdefault(w, []).append(k)
    same_dtw: list[float] = []
    for members in by_word.values():
        for a_pos, a in enumerate(members[:-1]):
            others = members[a_pos + 1 :]
            _, norm = batch_dtw(usable[a][2].features, [usable[b][2].features for b in others])
            same_dtw.extend(float(x) for x in norm)
    q = _quantile(same_dtw, quantile)
    vectors = (
        np.stack([segment_means(u.features, SEGMENTS) for _, _, u in usable])
        if usable
        else np.zeros((0, 1))
    )
    words = np.array([w for _, w, _ in usable])
    sq = np.sum(vectors * vectors, axis=1)
    same_seg: list[float] = []
    cross: list[tuple[int, int, float]] = []
    for a in range(len(usable)):
        d = np.sqrt(np.maximum(sq[a] + sq[a + 1 :] - 2.0 * vectors[a + 1 :] @ vectors[a], 0.0))
        same = words[a + 1 :] == words[a]
        same_seg.extend(float(x) for x in d[same])
        cross.extend((a, a + 1 + int(j), float(d[j])) for j in np.flatnonzero(~same))
    bound = _quantile(same_seg, quantile)
    report = CrossDupReport(
        q=q,
        threshold=None if q is None else dup_ratio * q,
        prefilter_bound=bound,
        n_same_word_pairs=len(same_dtw),
        n_candidates=0,
        dup_ratio=dup_ratio,
        quantile=quantile,
    )
    if q is None or bound is None:
        return report
    candidates = [(a, b) for a, b, d in cross if d < bound]
    report.n_candidates = len(candidates)
    threshold = dup_ratio * q
    for a, b in candidates:
        _, norm = batch_dtw(usable[a][2].features, [usable[b][2].features])
        if float(norm[0]) < threshold:
            report.duplicates.append(
                {"a": usable[a][0], "b": usable[b][0], "distance_norm": float(norm[0])}
            )
    return report
