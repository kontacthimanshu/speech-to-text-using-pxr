"""T028 - header-only WAV validation (data-model §1, research R-004, R-014)."""

from __future__ import annotations

import struct
import tracemalloc
from pathlib import Path

import numpy as np
import pytest

from pare.audio import WavInfo, inspect_wav, load_wav
from pare.config.limits import Limits
from pare.errors import AudioRefused
from pare.tools.make_signal_fixtures import write_wav

LIMITS = Limits()


def _tone(n: int = 1600) -> np.ndarray:
    return 0.5 * np.sin(2 * np.pi * 440 * np.arange(n) / 16000)


@pytest.mark.parametrize(
    ("bits", "fmt", "tag"),
    [
        (8, "pcm", "pcm_int"),
        (16, "pcm", "pcm_int"),
        (24, "pcm", "pcm_int"),
        (32, "float", "ieee_float"),
        (64, "float", "ieee_float"),
    ],
)
def test_inspect_supported_formats(tmp_path: Path, bits: int, fmt: str, tag: str) -> None:
    path = tmp_path / "a.wav"
    write_wav(path, _tone(), 16000, bits=bits, fmt=fmt)
    info = inspect_wav(path, LIMITS)
    assert isinstance(info, WavInfo)
    assert info.format_tag == tag
    assert info.bits_per_sample == bits
    assert info.sample_rate_hz == 16000
    assert info.channels == 1
    assert info.frame_count == 1600
    assert info.duration_s == pytest.approx(0.1)


def test_inspect_pcm32(tmp_path: Path) -> None:
    ints = (np.round(_tone() * 2**30)).astype("<i4")
    fmt = struct.pack("<HHIIHH", 1, 1, 16000, 64000, 4, 32)
    body = b"WAVEfmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", ints.nbytes)
    path = tmp_path / "p32.wav"
    path.write_bytes(b"RIFF" + struct.pack("<I", len(body) + ints.nbytes) + body + ints.tobytes())
    info = inspect_wav(path, LIMITS)
    assert (info.format_tag, info.bits_per_sample) == ("pcm_int", 32)
    raw = load_wav(path, LIMITS)
    assert raw.samples.shape == (1600, 1)
    np.testing.assert_allclose(raw.samples[:, 0], ints / 2**31, atol=0)


def test_inspect_extensible_unwraps_subformat(tmp_path: Path) -> None:
    pcm = (np.round(_tone() * 32767)).astype("<i2")
    guid_pcm = struct.pack("<H", 1) + bytes.fromhex("000000001000800000AA00389B71")
    ext = struct.pack("<HHIIHHHHI", 0xFFFE, 1, 16000, 32000, 2, 16, 22, 16, 4) + guid_pcm
    body = b"WAVEfmt " + struct.pack("<I", len(ext)) + ext
    body += b"data" + struct.pack("<I", pcm.nbytes) + pcm.tobytes()
    path = tmp_path / "ext.wav"
    path.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
    info = inspect_wav(path, LIMITS)
    assert (info.format_tag, info.bits_per_sample, info.frame_count) == ("pcm_int", 16, 1600)


def test_unknown_chunks_are_skipped(tmp_path: Path) -> None:
    pcm = (np.round(_tone() * 32767)).astype("<i2")
    fmt = struct.pack("<HHIIHH", 1, 1, 16000, 32000, 2, 16)
    body = b"WAVE" + b"LIST" + struct.pack("<I", 3) + b"abc\x00"  # odd size + pad byte
    body += b"fmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", pcm.nbytes)
    body += pcm.tobytes()
    path = tmp_path / "list.wav"
    path.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
    assert inspect_wav(path, LIMITS).frame_count == 1600


@pytest.mark.parametrize(
    ("limits", "code"),
    [
        (Limits(max_channels=1), "E-AUDIO-CHANNELS"),
        (Limits(min_sample_rate_hz=22050), "E-AUDIO-RATE"),
        (Limits(max_sample_rate_hz=8000), "E-AUDIO-RATE"),
        (Limits(max_duration_s=0.05), "E-AUDIO-TOO-LONG"),
        (Limits(max_wav_bytes=1000), "E-AUDIO-TOO-LARGE"),
        (Limits(max_work_bytes=1000), "E-AUDIO-MEMORY"),
    ],
)
def test_every_limit_enforced_from_header(tmp_path: Path, limits: Limits, code: str) -> None:
    path = tmp_path / "s.wav"
    write_wav(path, np.stack([_tone(), _tone()], axis=1), 16000)
    with pytest.raises(AudioRefused) as info:
        inspect_wav(path, limits)
    assert info.value.code == code
    assert info.value.found is not None
    assert info.value.required is not None


def test_huge_declared_data_refused_without_allocation(tmp_path: Path) -> None:
    fmt = struct.pack("<HHIIHH", 1, 1, 16000, 32000, 2, 16)
    body = b"WAVEfmt " + struct.pack("<I", 16) + fmt + b"data" + struct.pack("<I", 0xFFFFFFF0)
    body += b"\x00" * 960
    path = tmp_path / "huge.wav"
    path.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
    assert path.stat().st_size <= 1024
    tracemalloc.start()
    try:
        with pytest.raises(AudioRefused) as info:
            load_wav(path, LIMITS)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert info.value.code == "E-AUDIO-TOO-LARGE"
    assert peak < 1024 * 1024
