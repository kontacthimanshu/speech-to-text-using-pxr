"""Matrix reconstruction from a PXR and its sidecar only (acoustic-pxr-profile.md §3, FR-008)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal

import numpy as np
from numpy.typing import NDArray

from pare.features.logmel import TimingMap
from pare.pxr.acoustic import DecodedPxrMatrix, read_acoustic_pxr
from pare.pxr.port import PxrLimits
from pare.quantize import from_gray

PathLike = str | os.PathLike[str]


@dataclass(frozen=True)
class Reconstruction:
    gray: NDArray[np.uint8]
    db: NDArray[np.float32]
    frame_start_s: NDArray[np.float64]
    frame_center_s: NDArray[np.float64]
    original_duration_s: Decimal
    timing: TimingMap
    pxr_sha256: str
    matrix: DecodedPxrMatrix


def reconstruct(
    pxr: PathLike, sidecar: PathLike, limits: PxrLimits | None = None
) -> Reconstruction:
    """Opens exactly two files: the ``.pxr`` and its sidecar; never audio or float features."""
    decoded = read_acoustic_pxr(pxr, sidecar, limits or PxrLimits())
    if not isinstance(decoded, DecodedPxrMatrix):  # the sidecar binding guarantees timing
        raise TypeError("reconstruction needs a timed acoustic PXR")
    db = from_gray(decoded.gray, decoded.sidecar.mapping)
    timing = decoded.timing
    return Reconstruction(
        decoded.gray,
        db,
        timing.frame_starts(),
        timing.frame_centers(),
        timing.original_duration_s,
        timing,
        decoded.pxr_sha256,
        decoded,
    )
