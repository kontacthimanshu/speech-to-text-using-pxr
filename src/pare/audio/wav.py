"""Bounded RIFF/WAVE reader (data-model §1, research R-004, R-014).

Validation reads only the chunk headers up to and including the ``data`` chunk header. Every limit
is checked from header fields before sample bytes are read, so a hostile header cannot make PARE
allocate more than a few hundred bytes. Sample data is decoded with ``numpy.frombuffer``.
"""

from __future__ import annotations

import hashlib
import os
import struct
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import BinaryIO, Literal

import numpy as np
from numpy.typing import NDArray

from pare.config.limits import Limits
from pare.errors import AudioRefused

PathLike = str | os.PathLike[str]
FormatTag = Literal["pcm_int", "ieee_float"]

_PCM, _FLOAT, _EXTENSIBLE = 0x0001, 0x0003, 0xFFFE
_PCM_BITS = (8, 16, 24, 32)
_FLOAT_BITS = (32, 64)
_MAX_HEADER_CHUNKS = 64
_MAX_SKIPPED_CHUNK = 16 * 1024 * 1024


@dataclass(frozen=True)
class WavInfo:
    """Header facts of a validated WAV file."""

    format_tag: FormatTag
    bits_per_sample: int
    sample_rate_hz: int
    channels: int
    frame_count: int
    block_align: int
    byte_length: int
    data_offset: int
    data_bytes: int

    @property
    def duration_s(self) -> float:
        return self.frame_count / self.sample_rate_hz

    @property
    def duration(self) -> Decimal:
        """Exact duration ``frame_count / sample_rate_hz``."""
        return Decimal(self.frame_count) / Decimal(self.sample_rate_hz)


@dataclass(frozen=True)
class RawAudio:
    """Decoded samples as float64 in [-1, 1], shape ``(frames, channels)``, plus original bytes."""

    info: WavInfo
    samples: NDArray[np.float64]
    wav_bytes: bytes
    wav_sha256: str
    source_name: str


def _refuse(
    code: str, message: str, *, field: str, found: object, required: object
) -> AudioRefused:
    return AudioRefused(code, message, field=field, found=found, required=required)


def _read_exact(handle: BinaryIO, n: int, what: str) -> bytes:
    data = handle.read(n)
    if len(data) != n:
        raise _refuse(
            "E-AUDIO-TRUNCATED",
            f"file ends inside the {what}",
            field=what,
            found=f"{len(data)} bytes",
            required=f"{n} bytes",
        )
    return data


def _parse_fmt(body: bytes) -> tuple[FormatTag, int, int, int, int]:
    """Return (format_tag, channels, rate, block_align, bits)."""
    if len(body) < 16:
        raise _refuse(
            "E-AUDIO-TRUNCATED",
            "fmt chunk shorter than 16 bytes",
            field="fmt",
            found=len(body),
            required=">= 16 bytes",
        )
    tag, channels, rate, _byte_rate, block_align, bits = struct.unpack("<HHIIHH", body[:16])
    if tag == _EXTENSIBLE:
        if len(body) < 40:
            raise _refuse(
                "E-AUDIO-UNSUPPORTED-FORMAT",
                "WAVE_FORMAT_EXTENSIBLE fmt too short",
                field="fmt",
                found=len(body),
                required="40 bytes",
            )
        tag = struct.unpack("<H", body[24:26])[0]
        guid_tail = body[26:40]
        if guid_tail != bytes.fromhex("000000001000800000AA00389B71"):
            raise _refuse(
                "E-AUDIO-UNSUPPORTED-FORMAT",
                "unknown extensible sub-format GUID",
                field="fmt.subformat",
                found=guid_tail.hex(),
                required="KSDATAFORMAT",
            )
    if tag == _PCM and bits in _PCM_BITS:
        kind: FormatTag = "pcm_int"
    elif tag == _FLOAT and bits in _FLOAT_BITS:
        kind = "ieee_float"
    else:
        raise _refuse(
            "E-AUDIO-UNSUPPORTED-FORMAT",
            "only PCM 8/16/24/32-bit and IEEE float 32/64-bit are supported",
            field="fmt.format_tag",
            found=f"tag=0x{tag:04X} bits={bits}",
            required="PCM 8/16/24/32 or IEEE float 32/64",
        )
    return kind, channels, rate, block_align, bits


def _scan(handle: BinaryIO, file_size: int, limits: Limits) -> WavInfo:
    if file_size == 0:
        raise _refuse("E-AUDIO-EMPTY", "file is empty", field="file", found=0, required="> 0 bytes")
    if file_size > limits.max_wav_bytes:
        raise _refuse(
            "E-AUDIO-TOO-LARGE",
            "file exceeds the byte limit",
            field="file",
            found=file_size,
            required=f"<= {limits.max_wav_bytes}",
        )
    head = handle.read(12)
    if len(head) >= 4 and head[:4] != b"RIFF":
        raise _refuse(
            "E-AUDIO-NOT-RIFF",
            "not a RIFF file",
            field="riff",
            found=head[:4].hex(),
            required="RIFF",
        )
    if len(head) < 12:
        raise _refuse(
            "E-AUDIO-TRUNCATED",
            "file ends inside the RIFF header",
            field="riff",
            found=f"{len(head)} bytes",
            required="12 bytes",
        )
    if head[8:12] != b"WAVE":
        raise _refuse(
            "E-AUDIO-NOT-RIFF",
            "RIFF form type is not WAVE",
            field="riff.form",
            found=head[8:12].hex(),
            required="WAVE",
        )
    fmt: tuple[FormatTag, int, int, int, int] | None = None
    offset = 12
    for _ in range(_MAX_HEADER_CHUNKS):
        if offset + 8 > file_size:
            break
        header = _read_exact(handle, 8, "chunk header")
        cid, size = header[:4], struct.unpack("<I", header[4:])[0]
        offset += 8
        if cid == b"fmt ":
            if size > 4096:
                raise _refuse(
                    "E-AUDIO-UNSUPPORTED-FORMAT",
                    "fmt chunk implausibly large",
                    field="fmt",
                    found=size,
                    required="<= 4096 bytes",
                )
            fmt = _parse_fmt(_read_exact(handle, size, "fmt chunk"))
            handle.seek(size % 2, os.SEEK_CUR)
            offset += size + size % 2
            continue
        if cid == b"data":
            if fmt is None:
                raise _refuse(
                    "E-AUDIO-CHUNK-ORDER",
                    "data chunk precedes fmt",
                    field="data",
                    found="data before fmt",
                    required="fmt before data",
                )
            return _validate(fmt, size, offset, file_size, limits)
        if size > _MAX_SKIPPED_CHUNK or offset + size > file_size:
            raise _refuse(
                "E-AUDIO-TRUNCATED",
                "chunk extends beyond end of file",
                field=cid.decode("latin-1"),
                found=size,
                required=f"<= {file_size - offset}",
            )
        handle.seek(size + size % 2, os.SEEK_CUR)
        offset += size + size % 2
    if fmt is None:
        raise _refuse(
            "E-AUDIO-CHUNK-ORDER",
            "no fmt chunk",
            field="fmt",
            found="missing",
            required="one fmt chunk",
        )
    raise _refuse(
        "E-AUDIO-NO-DATA", "no data chunk", field="data", found="missing", required="one data chunk"
    )


def _validate(
    fmt: tuple[FormatTag, int, int, int, int],
    size: int,
    offset: int,
    file_size: int,
    limits: Limits,
) -> WavInfo:
    kind, channels, rate, block_align, bits = fmt
    if size > limits.max_wav_bytes:
        raise _refuse(
            "E-AUDIO-TOO-LARGE",
            "declared data exceeds the byte limit",
            field="data.size",
            found=size,
            required=f"<= {limits.max_wav_bytes}",
        )
    if offset + size > file_size:
        raise _refuse(
            "E-AUDIO-TRUNCATED",
            "data chunk extends beyond end of file",
            field="data.size",
            found=size,
            required=f"<= {file_size - offset}",
        )
    if size == 0:
        raise _refuse(
            "E-AUDIO-NO-DATA", "data chunk is empty", field="data.size", found=0, required="> 0"
        )
    if not 1 <= channels <= limits.max_channels:
        raise _refuse(
            "E-AUDIO-CHANNELS",
            "channel count outside the limit",
            field="channels",
            found=channels,
            required=f"1..{limits.max_channels}",
        )
    if not limits.min_sample_rate_hz <= rate <= limits.max_sample_rate_hz:
        raise _refuse(
            "E-AUDIO-RATE",
            "sample rate outside the limit",
            field="sample_rate_hz",
            found=rate,
            required=f"{limits.min_sample_rate_hz}..{limits.max_sample_rate_hz}",
        )
    expected_align = channels * bits // 8
    if block_align != expected_align:
        raise _refuse(
            "E-AUDIO-BLOCK-ALIGN",
            "block_align inconsistent with the format",
            field="block_align",
            found=block_align,
            required=expected_align,
        )
    if size % block_align:
        raise _refuse(
            "E-AUDIO-BLOCK-ALIGN",
            "data length is not a multiple of block_align",
            field="data.size",
            found=size,
            required=f"multiple of {block_align}",
        )
    frames = size // block_align
    duration = frames / rate
    if duration > limits.max_duration_s:
        raise _refuse(
            "E-AUDIO-TOO-LONG",
            "duration exceeds the limit",
            field="duration_s",
            found=f"{duration:.6f}",
            required=f"<= {limits.max_duration_s}",
        )
    resampled = -(-frames * 16000 // rate)
    work = (
        size
        + frames * channels * 8
        + frames * 8
        + resampled * 8 * 4
        + resampled // 160 * 257 * 8 * 2
    )
    if work > limits.max_work_bytes:
        raise _refuse(
            "E-AUDIO-MEMORY",
            "estimated working memory exceeds the limit",
            field="memory",
            found=work,
            required=f"<= {limits.max_work_bytes}",
        )
    return WavInfo(kind, bits, rate, channels, frames, block_align, file_size, offset, size)


def inspect_wav(path: PathLike, limits: Limits) -> WavInfo:
    """Validate a WAV file from its headers only; raises :class:`AudioRefused`."""
    file = Path(path)
    with file.open("rb") as handle:
        return _scan(handle, file.stat().st_size, limits)


def _decode(data: bytes, info: WavInfo) -> NDArray[np.float64]:
    if info.format_tag == "ieee_float":
        samples = np.frombuffer(data, dtype="<f4" if info.bits_per_sample == 32 else "<f8")
        if not np.all(np.isfinite(samples)):
            bad = int(np.flatnonzero(~np.isfinite(samples))[0])
            raise _refuse(
                "E-AUDIO-NONFINITE",
                "float samples contain NaN or Inf",
                field="data",
                found=f"sample {bad}",
                required="finite values",
            )
        out = samples.astype(np.float64)
    elif info.bits_per_sample == 8:
        out = (np.frombuffer(data, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
    elif info.bits_per_sample == 16:
        out = np.frombuffer(data, dtype="<i2").astype(np.float64) / 32768.0
    elif info.bits_per_sample == 24:
        raw = np.frombuffer(data, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        ints = raw[:, 0] | (raw[:, 1] << 8) | (raw[:, 2] << 16)
        ints = np.where(ints >= 1 << 23, ints - (1 << 24), ints)
        out = ints.astype(np.float64) / float(1 << 23)
    else:
        out = np.frombuffer(data, dtype="<i4").astype(np.float64) / float(1 << 31)
    return out.reshape(info.frame_count, info.channels)


def load_wav(path: PathLike, limits: Limits) -> RawAudio:
    """Validate, then read and decode a WAV file."""
    file = Path(path)
    with file.open("rb") as handle:
        info = _scan(handle, file.stat().st_size, limits)
        handle.seek(0)
        wav_bytes = handle.read(info.byte_length)
    payload = wav_bytes[info.data_offset : info.data_offset + info.data_bytes]
    samples = _decode(payload, info)
    digest = "sha256:" + hashlib.sha256(wav_bytes).hexdigest()
    return RawAudio(info, samples, wav_bytes, digest, file.name)


def load_wav_bytes(data: bytes, limits: Limits, source_name: str = "<memory>") -> RawAudio:
    """Validate and decode in-memory WAV bytes with the same checks as :func:`load_wav`."""
    import io

    handle = io.BytesIO(data)
    info = _scan(handle, len(data), limits)
    wav_bytes = data[: info.byte_length]
    payload = wav_bytes[info.data_offset : info.data_offset + info.data_bytes]
    samples = _decode(payload, info)
    digest = "sha256:" + hashlib.sha256(wav_bytes).hexdigest()
    return RawAudio(info, samples, wav_bytes, digest, source_name)
