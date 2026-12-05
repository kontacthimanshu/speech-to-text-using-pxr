"""Codec port: the ``PxrCodec`` protocol, decode limits and backend selection (research R-002)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Protocol, runtime_checkable

import numpy as np
from numpy.typing import NDArray

from pare.errors import ConfigError

Profile = Literal["readable", "compact"]
MiB = 1024 * 1024


@dataclass(frozen=True)
class PxrLimits:
    """Bounds applied before allocation: per-dimension (PXR1 default 4096) and document bytes."""

    max_dimension: int = 4096
    max_bytes: int = 16 * MiB


@runtime_checkable
class PxrCodec(Protocol):
    name: str
    version: str

    def encode(self, rgb: NDArray[np.uint8], *, profile: Profile = "readable") -> bytes: ...

    def decode(self, data: bytes, *, limits: PxrLimits) -> NDArray[np.uint8]: ...


def get_codec(backend: Literal["native", "reference"], **opts: Any) -> PxrCodec:
    """Return the configured backend; both produce byte-identical canonical documents."""
    if backend == "native":
        from pare.pxr.native.codec import NativePxrCodec

        return NativePxrCodec()
    if backend == "reference":
        from pare.pxr.reference import ReferenceCssimgCodec

        return ReferenceCssimgCodec(**opts)
    raise ConfigError(
        "E-CONFIG-INVALID",
        "unknown PXR backend",
        field="pxr.backend",
        found=backend,
        required="native | reference",
    )
