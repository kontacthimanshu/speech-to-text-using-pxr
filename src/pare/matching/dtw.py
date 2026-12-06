"""Constrained DTW ``pare-dtw-slope2-v1`` (research R2-007).

* Local distance: Euclidean distance between frames.
* Steps into ``(i, j)``: from ``(i-1, j-1)`` weight ``2·d(i,j)``; from ``(i-1, j-2)`` weight
  ``2·d(i,j-1) + d(i,j)``; from ``(i-2, j-1)`` weight ``2·d(i-1,j) + d(i,j)``. Start
  ``2·d(0,0)``. Every complete path has total weight ``n + m``; ``distance_norm = raw / (n + m)``.
* Sakoe-Chiba band, radius ``r = max(ceil(band_ratio · max(n, m)), |n - m|)``: cell ``(i, j)``
  and the intermediate cell of a slope step must satisfy
  ``|j·(n-1) - i·(m-1)| <= r·max(n-1, m-1)``.
* Infeasible when ``max(n, m) > max_length_ratio · min(n, m)`` or when no path exists.

Row ``i`` of the accumulated cost depends only on rows ``i-1`` and ``i-2``, so the DP is exact and
vectorised across all templates and template frames one query row at a time. Pairwise functions
(:func:`dtw_distance`, :func:`dtw_align`) use exact difference-based local distances; the batch
scorer uses ``|q|^2 + |t|^2 - 2 q·t`` per template (identical whatever the chunking).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from numpy.typing import NDArray

from pare.errors import RecognitionRefused
from pare.matching.base import (
    AlignmentPath,
    PreparedDictionary,
    TemplateScore,
    alignment_from_path,
)
from pare.matching.frontend import PreparedUtterance

F64 = NDArray[np.float64]
INF = np.inf


def band_radius(n: int, m: int, band_ratio: float) -> int:
    return max(math.ceil(band_ratio * max(n, m)), abs(n - m))


def feasible(n: int, m: int, max_length_ratio: float = 2.0) -> bool:
    return n > 0 and m > 0 and max(n, m) <= max_length_ratio * min(n, m)


def _band(n: int, m: NDArray[np.int64], width: int, band_ratio: float) -> NDArray[np.bool_]:
    """``allowed[i, k, j]`` for a query of ``n`` frames and templates of lengths ``m``."""
    i = np.arange(n)[:, None, None]
    j = np.arange(width)[None, None, :]
    mk = m[None, :, None]
    r = np.array([band_radius(n, int(x), band_ratio) for x in m])[None, :, None]
    scale = np.maximum(n - 1, mk - 1)
    inside = np.abs(j * (n - 1) - i * (mk - 1)) <= r * scale
    allowed: NDArray[np.bool_] = inside & (j < mk)
    return allowed


def _accumulate(d: F64) -> F64:
    """Accumulated cost ``D[i, k, j]`` from local distances ``d[i, k, j]`` (inf = outside band)."""
    n = d.shape[0]
    acc = np.full_like(d, INF)
    acc[0, :, 0] = 2.0 * d[0, :, 0]
    for i in range(1, n):
        row = np.full(d.shape[1:], INF)
        row[:, 1:] = acc[i - 1, :, :-1] + 2.0 * d[i, :, 1:]
        if d.shape[2] > 2:
            step = acc[i - 1, :, :-2] + 2.0 * d[i, :, 1:-1] + d[i, :, 2:]
            np.minimum(row[:, 2:], step, out=row[:, 2:])
        if i >= 2:
            step = acc[i - 2, :, :-1] + 2.0 * d[i - 1, :, 1:] + d[i, :, 1:]
            np.minimum(row[:, 1:], step, out=row[:, 1:])
        acc[i] = row
    return acc


def _exact_local(a: NDArray[np.floating], b: NDArray[np.floating]) -> F64:
    diff = np.asarray(a, np.float64)[:, None, :] - np.asarray(b, np.float64)[None, :, :]
    local: F64 = np.sqrt(np.sum(diff * diff, axis=2))
    return local


def dtw_align(
    a: NDArray[np.floating],
    b: NDArray[np.floating],
    *,
    band_ratio: float = 0.25,
    max_length_ratio: float = 2.0,
) -> tuple[float, float, list[tuple[int, int]]] | None:
    """Exact pairwise DTW with the optimal path (unit cells from ``(0,0)`` to ``(n-1,m-1)``)."""
    n, m = len(a), len(b)
    if not feasible(n, m, max_length_ratio):
        return None
    allowed = _band(n, np.array([m]), m, band_ratio)[:, 0, :]
    d = np.where(allowed, _exact_local(a, b), INF)
    acc = np.full((n, m), INF)
    choice = np.full((n, m), -1, dtype=np.int8)
    acc[0, 0] = 2.0 * d[0, 0]
    for i in range(1, n):
        cand = np.full((3, m), INF)
        cand[0, 1:] = acc[i - 1, :-1] + 2.0 * d[i, 1:]
        if m > 2:
            cand[1, 2:] = acc[i - 1, :-2] + 2.0 * d[i, 1:-1] + d[i, 2:]
        if i >= 2:
            cand[2, 1:] = acc[i - 2, :-1] + 2.0 * d[i - 1, 1:] + d[i, 1:]
        best = np.argmin(cand, axis=0)  # first minimum: diagonal, (1,2), (2,1)
        acc[i] = cand[best, np.arange(m)]
        choice[i] = np.where(np.isinf(acc[i]), -1, best)
    raw = float(acc[n - 1, m - 1])
    if math.isinf(raw):
        return None
    path: list[tuple[int, int]] = []
    i, j = n - 1, m - 1
    while (i, j) != (0, 0):
        path.append((i, j))
        step = int(choice[i, j])
        if step == 0:
            i, j = i - 1, j - 1
        elif step == 1:
            path.append((i, j - 1))
            i, j = i - 1, j - 2
        else:
            path.append((i - 1, j))
            i, j = i - 2, j - 1
    path.append((0, 0))
    path.reverse()
    return raw, raw / (n + m), path


def dtw_distance(
    a: NDArray[np.floating],
    b: NDArray[np.floating],
    *,
    band_ratio: float = 0.25,
    max_length_ratio: float = 2.0,
) -> tuple[float, float] | None:
    """``(raw, normalised)`` distance, or ``None`` when infeasible."""
    n, m = len(a), len(b)
    if not feasible(n, m, max_length_ratio):
        return None
    allowed = _band(n, np.array([m]), m, band_ratio)
    d = np.where(allowed, _exact_local(a, b)[:, None, :], INF)
    raw = float(_accumulate(d)[n - 1, 0, m - 1])
    if math.isinf(raw):
        return None
    return raw, raw / (n + m)


def batch_dtw(
    query: NDArray[np.floating],
    templates: Sequence[NDArray[np.floating]],
    *,
    band_ratio: float = 0.25,
    max_length_ratio: float = 2.0,
    chunk_templates: int = 256,
    max_cells: int | None = None,
) -> tuple[F64, F64]:
    """Raw and normalised distances of ``query`` to every template (``inf`` when infeasible)."""
    n = len(query)
    lengths = np.array([len(t) for t in templates], dtype=np.int64)
    cells = int(n * lengths.sum())
    if max_cells is not None and cells > max_cells:
        raise RecognitionRefused(
            "E-LIMIT-DTW",
            "DTW work exceeds the cell limit",
            field="dtw_cells",
            found=cells,
            required=max_cells,
        )
    raw = np.full(len(templates), INF)
    q = np.asarray(query, np.float64)
    qq = np.sum(q * q, axis=1)
    usable = [k for k, m in enumerate(lengths) if feasible(n, int(m), max_length_ratio)]
    usable.sort(key=lambda k: (int(lengths[k]), k))  # similar lengths share a chunk
    for start in range(0, len(usable), max(1, chunk_templates)):
        idx = usable[start : start + max(1, chunk_templates)]
        width = int(lengths[idx].max())
        local = np.full((n, len(idx), width), INF)
        for slot, k in enumerate(idx):
            t = np.asarray(templates[k], np.float64)
            sq = qq[:, None] + np.sum(t * t, axis=1)[None, :] - 2.0 * (q @ t.T)
            local[:, slot, : len(t)] = np.sqrt(np.maximum(sq, 0.0))
        local = np.where(_band(n, lengths[idx], width, band_ratio), local, INF)
        acc = _accumulate(local)
        raw[idx] = acc[n - 1, np.arange(len(idx)), lengths[idx] - 1]
    norm = raw / (n + lengths)
    return raw, norm


# --- matcher ------------------------------------------------------------------------------------


class DtwMatcher:
    matcher_id = "pare-dtw-slope2-v1"
    version = "1"

    def __init__(self, params: Mapping[str, Any], *, chunk_templates: int = 256) -> None:
        self.params = dict(params)
        self.band_ratio = float(self.params["band_ratio"])
        self.max_length_ratio = float(self.params["max_length_ratio"])
        self.chunk_templates = chunk_templates

    def pair_distance(self, a: NDArray[np.floating], b: NDArray[np.floating]) -> float | None:
        got = dtw_distance(a, b, band_ratio=self.band_ratio, max_length_ratio=self.max_length_ratio)
        return None if got is None else got[1]

    def score(
        self,
        query: PreparedUtterance,
        dictionary: PreparedDictionary,
        *,
        max_cells: int | None = None,
    ) -> list[TemplateScore]:
        usable = [k for k, u in enumerate(dictionary.utterances) if u.status == "ok"]
        raw_all = np.full(len(dictionary.utterances), INF)
        norm_all = np.full(len(dictionary.utterances), INF)
        if query.n_frames and usable:
            raw, norm = batch_dtw(
                query.features,
                [dictionary.utterances[k].features for k in usable],
                band_ratio=self.band_ratio,
                max_length_ratio=self.max_length_ratio,
                chunk_templates=self.chunk_templates,
                max_cells=max_cells,
            )
            raw_all[usable], norm_all[usable] = raw, norm
        return [
            TemplateScore(
                entry.template_id,
                entry.word_id,
                float(raw_all[k]),
                float(norm_all[k]),
                bool(np.isfinite(raw_all[k])),
            )
            for k, entry in enumerate(dictionary.templates)
        ]

    def align(self, query: PreparedUtterance, template: PreparedUtterance) -> AlignmentPath | None:
        got = dtw_align(
            query.features,
            template.features,
            band_ratio=self.band_ratio,
            max_length_ratio=self.max_length_ratio,
        )
        return None if got is None else alignment_from_path(got[2], query, template)
