"""Native PXR1 backend (default under owner option A; differential-tested against cssimg)."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from pare import __version__
from pare.pxr.native.decoder import decode_pxr
from pare.pxr.native.writer import encode_pxr
from pare.pxr.port import Profile, PxrLimits


class NativePxrCodec:
    name = "native"
    version = f"pare-pxr1-native/{__version__}"

    def encode(self, rgb: NDArray[np.uint8], *, profile: Profile = "readable") -> bytes:
        return encode_pxr(rgb, profile)

    def decode(self, data: bytes, *, limits: PxrLimits) -> NDArray[np.uint8]:
        return decode_pxr(data, limits)
