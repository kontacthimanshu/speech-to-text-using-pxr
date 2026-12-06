"""Matching frontend ``pare-frontend-v1`` (research R2-006, data-model §4).

Steps, in order, on a ``(n_bands, T)`` dB matrix:

1. *Dequantise* (PXR input only): ``dB = db_min + (db_max - db_min) · v / (levels - 1)`` with the
   mapping recorded in the sidecar (the fixed default mapping when there is no sidecar, flagged
   ``timing_unknown``).
2. *Frame level*: ``e[t]`` = mean over bands of ``dB[:, t]``; ``peak = max e``. A peak below
   ``silence_floor_db`` gives ``no_speech``.
3. *Active frames*: ``e[t] >= peak - endpoint_rel_db``. Inactive gaps shorter than
   ``endpoint_gap_frames`` between active frames are closed.
4. *Segments*: runs of active frames; runs shorter than ``min_speech_frames`` are clicks and are
   dropped. No segment left gives ``no_speech``.
5. *Span*: from the first frame of the first segment to the last frame of the last segment
   (a stop closure inside a word never splits it). A span shorter than ``min_span_frames`` gives
   ``too_short`` (reported as ``duration_out_of_range``).
6. *Normalise*: the per-band mean over the span is subtracted (declared nuisance normalisation,
   FR-032). Output ``features`` is ``float32[T_span, n_bands]``.

Only :class:`~pare.pxr.acoustic.DecodedPxrMatrix` (the primary path) or an explicitly labelled
:class:`FeatureMatrix` (baselines in ``pare.evaluation.representations``) is accepted.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import pairwise
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field

from pare.features.config import GrayscaleMapping
from pare.pxr.acoustic import DecodedPxrMatrix, TimingUnknownMatrix
from pare.quantize import from_gray

Status = Literal["ok", "no_speech", "too_short"]


class FrontendConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    frontend_id: str = "pare-frontend-v1"
    endpoint_rel_db: float = Field(default=35.0, gt=0)
    endpoint_gap_frames: int = Field(default=5, ge=0)
    min_speech_frames: int = Field(default=5, ge=1)
    min_span_frames: int = Field(default=15, ge=1)
    silence_floor_db: float = -70.0
    mean_normalise: bool = True


DEFAULT_FRONTEND = FrontendConfig()


@dataclass(frozen=True)
class FeatureMatrix:
    """A non-PXR ``(n_bands, T)`` matrix for a declared baseline representation."""

    db: NDArray[np.float32]
    frame_hop_s: float | None
    representation: str


@dataclass(frozen=True)
class PreparedUtterance:
    features: NDArray[np.float32]
    span: tuple[int, int]
    frame_hop_s: float | None
    status: Status
    flags: list[str] = field(default_factory=list)
    n_frames_total: int = 0

    @property
    def n_frames(self) -> int:
        return int(self.features.shape[0])


def _close_gaps(active: NDArray[np.bool_], max_gap: int) -> NDArray[np.bool_]:
    out = active.copy()
    idx = np.flatnonzero(active)
    if idx.size < 2:
        return out
    for left, right in pairwise(idx):
        gap = int(right - left - 1)
        if 0 < gap < max_gap:
            out[left + 1 : right] = True
    return out


def _runs(active: NDArray[np.bool_]) -> list[tuple[int, int]]:
    padded = np.concatenate(([False], active, [False])).astype(np.int8)
    edges = np.flatnonzero(np.diff(padded))
    return [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2], strict=True)]


def find_span(db: NDArray[np.floating], cfg: FrontendConfig) -> tuple[Status, tuple[int, int]]:
    """Endpoint a ``(n_bands, T)`` dB matrix; returns the status and the ``[start, end)`` span."""
    if db.shape[1] == 0:
        return "no_speech", (0, 0)
    energy = db.astype(np.float64).mean(axis=0)
    peak = float(energy.max())
    if peak < cfg.silence_floor_db:
        return "no_speech", (0, 0)
    active = _close_gaps(energy >= peak - cfg.endpoint_rel_db, cfg.endpoint_gap_frames)
    segments = [(a, b) for a, b in _runs(active) if b - a >= cfg.min_speech_frames]
    if not segments:
        return "no_speech", (0, 0)
    span = (segments[0][0], segments[-1][1])
    if span[1] - span[0] < cfg.min_span_frames:
        return "too_short", span
    return "ok", span


def prepare_db(
    db: NDArray[np.floating],
    cfg: FrontendConfig = DEFAULT_FRONTEND,
    *,
    frame_hop_s: float | None,
    flags: list[str] | None = None,
) -> PreparedUtterance:
    status, (start, end) = find_span(db, cfg)
    feats = np.ascontiguousarray(db[:, start:end].T, dtype=np.float64)
    if cfg.mean_normalise and feats.shape[0]:
        feats = feats - feats.mean(axis=0, keepdims=True)
    return PreparedUtterance(
        features=feats.astype(np.float32),
        span=(start, end),
        frame_hop_s=frame_hop_s,
        status=status,
        flags=sorted(flags or []),
        n_frames_total=int(db.shape[1]),
    )


def prepare(
    m: DecodedPxrMatrix | TimingUnknownMatrix | FeatureMatrix,
    cfg: FrontendConfig = DEFAULT_FRONTEND,
) -> PreparedUtterance:
    """Dequantise (PXR), endpoint and normalise one utterance."""
    if isinstance(m, DecodedPxrMatrix):
        db = from_gray(m.gray, m.sidecar.mapping)
        hop = m.timing.hop_length / m.timing.sample_rate_hz
        return prepare_db(db, cfg, frame_hop_s=hop)
    if isinstance(m, TimingUnknownMatrix):
        db = from_gray(m.gray, GrayscaleMapping())
        return prepare_db(db, cfg, frame_hop_s=None, flags=["timing_unknown"])
    if isinstance(m, FeatureMatrix):
        return prepare_db(np.asarray(m.db), cfg, frame_hop_s=m.frame_hop_s)
    raise TypeError(
        "prepare() accepts a DecodedPxrMatrix (primary path) or a labelled FeatureMatrix "
        f"(baselines), not {type(m).__name__}"
    )
