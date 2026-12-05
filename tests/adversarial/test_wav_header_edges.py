"""Hand-built WAV headers for chunk-walk and fmt edge cases (FR-002, NFR-005)."""

from __future__ import annotations

import struct

import numpy as np
import pytest

from pare.audio import load_wav_bytes
from pare.config.limits import Limits
from pare.errors import AudioRefused

PCM_GUID_TAIL = bytes.fromhex("000000001000800000AA00389B71")


def fmt_body(tag: int = 1, channels: int = 1, rate: int = 16000, bits: int = 16) -> bytes:
    align = channels * bits // 8
    return struct.pack("<HHIIHH", tag, channels, rate, rate * align, align, bits)


def chunk(cid: bytes, body: bytes) -> bytes:
    return cid + struct.pack("<I", len(body)) + body + (b"\0" if len(body) % 2 else b"")


def riff(*chunks: bytes) -> bytes:
    body = b"WAVE" + b"".join(chunks)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def extensible(sub_tag: int, tail: bytes = PCM_GUID_TAIL, bits: int = 16) -> bytes:
    base = fmt_body(0xFFFE, 1, 16000, bits)
    ext = struct.pack("<HHI", 22, bits, 0x4) + struct.pack("<H", sub_tag) + tail
    return base + ext


def refused(data: bytes) -> str:
    with pytest.raises(AudioRefused) as info:
        load_wav_bytes(data, Limits())
    return info.value.code


SAMPLES = struct.pack("<4h", 0, 1000, -1000, 0)


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"RIFF\x04\x00\x00", "E-AUDIO-TRUNCATED"),
        (b"RIFF" + struct.pack("<I", 4) + b"AVI ", "E-AUDIO-NOT-RIFF"),
        (riff(chunk(b"fmt ", fmt_body()[:12]), chunk(b"data", SAMPLES)), "E-AUDIO-TRUNCATED"),
        (riff(chunk(b"fmt ", fmt_body()[:16] + b"\0" * 8)), "E-AUDIO-NO-DATA"),
        (riff(chunk(b"LIST", b"INFOxxxx")), "E-AUDIO-CHUNK-ORDER"),
        (riff(chunk(b"fmt ", b"\0" * 5000)), "E-AUDIO-UNSUPPORTED-FORMAT"),
        (
            riff(chunk(b"fmt ", extensible(1)[:30]), chunk(b"data", SAMPLES)),
            "E-AUDIO-UNSUPPORTED-FORMAT",
        ),
        (
            riff(chunk(b"fmt ", extensible(1, tail=b"\x01" * 14)), chunk(b"data", SAMPLES)),
            "E-AUDIO-UNSUPPORTED-FORMAT",
        ),
        (
            riff(
                chunk(b"fmt ", fmt_body(bits=16)[:12] + struct.pack("<HH", 4, 16)),
                chunk(b"data", SAMPLES),
            ),
            "E-AUDIO-BLOCK-ALIGN",
        ),
        (
            riff(chunk(b"fmt ", fmt_body()), b"LIST" + struct.pack("<I", 10**6) + b"xx"),
            "E-AUDIO-TRUNCATED",
        ),
    ],
    ids=[
        "riff-short",
        "not-wave",
        "fmt-short",
        "no-data",
        "no-fmt",
        "fmt-huge",
        "extensible-short",
        "extensible-guid",
        "block-align",
        "chunk-beyond-eof",
    ],
)
def test_refusals(data: bytes, code: str) -> None:
    assert refused(data) == code


def test_extensible_pcm_and_odd_chunks_are_accepted() -> None:
    data = riff(chunk(b"fmt ", extensible(1)), chunk(b"junk", b"odd"), chunk(b"data", SAMPLES))
    audio = load_wav_bytes(data, Limits())
    assert audio.info.channels == 1
    np.testing.assert_allclose(audio.samples.reshape(-1), [0, 1000 / 32768, -1000 / 32768, 0])


def test_eight_bit_pcm_is_offset_binary() -> None:
    data = riff(chunk(b"fmt ", fmt_body(bits=8)), chunk(b"data", bytes([128, 192, 64, 128])))
    audio = load_wav_bytes(data, Limits())
    np.testing.assert_allclose(audio.samples.reshape(-1), [0.0, 0.5, -0.5, 0.0])
