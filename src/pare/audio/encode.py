"""Write canonical 16-bit PCM WAV bytes (round-trips bit-exactly through ``load_wav``)."""

from __future__ import annotations

import struct

import numpy as np
from numpy.typing import NDArray

from pare.audio.normalize import to_pcm16


def pcm16_wav_bytes(samples: NDArray[np.floating], sample_rate_hz: int) -> bytes:
    """Mono float samples in [-1, 1) -> RIFF/WAVE PCM16 using the canonical PCM16 rule."""
    payload, _ = to_pcm16(np.asarray(samples, dtype=np.float64).reshape(-1))
    fmt = struct.pack("<HHIIHH", 1, 1, sample_rate_hz, sample_rate_hz * 2, 2, 16)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt
    body += b"data" + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", len(body)) + body
