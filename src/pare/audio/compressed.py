"""Decode a compressed ``.m4a`` (AAC or ALAC in an MP4 container) into a float32 WAV.

The decoder only unpacks the container and the audio codec, through PyAV's bundled FFmpeg
libraries (the optional ``m4a`` extra). It never analyses speech. Samples keep their own sample rate
and channel count, so the unchanged Phase 1 WAV validation and normalisation (downmix, resampling,
limits) decide everything after this point, exactly as for a WAV input.

Bounds, in order:
- the file size is checked before the file is opened;
- the container is forced to the MP4 demuxer, whatever the file contains;
- the codec must be AAC or ALAC;
- the channel count is checked before decoding;
- decoding stops as soon as the decoded length passes the duration limit.
"""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from pare.config.limits import Limits
from pare.errors import AudioRefused, ConfigError

SUFFIXES: Final = (".m4a",)
CODECS: Final = ("aac", "alac")
CONTAINER: Final = "mp4"


@dataclass(frozen=True)
class DecodedAudio:
    """A decoded compressed file: WAV bytes (IEEE float32) plus its provenance."""

    wav_bytes: bytes
    source_sha256: str
    codec: str
    decoder: str
    sample_rate_hz: int
    channels: int
    frame_count: int


def is_compressed(path: Path | str) -> bool:
    return Path(path).suffix.lower() in SUFFIXES


def float32_wav_bytes(samples: NDArray[np.floating], sample_rate_hz: int) -> bytes:
    """``samples`` ``(channels, frames)`` -> RIFF/WAVE IEEE float32, interleaved."""
    x = np.atleast_2d(np.asarray(samples, dtype="<f4"))
    channels = int(x.shape[0])
    payload = np.ascontiguousarray(x.T).tobytes()
    block = 4 * channels
    fmt = struct.pack("<HHIIHH", 3, channels, sample_rate_hz, sample_rate_hz * block, block, 32)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt
    body += b"data" + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", len(body)) + body


def _refuse(code: str, message: str, **kw: Any) -> AudioRefused:
    return AudioRefused(code, message, **kw)


def _import_av() -> Any:
    try:
        import av
    except ImportError as exc:
        raise ConfigError(
            "E-AUDIO-DECODER-MISSING",
            "decoding .m4a needs the optional m4a extra (PyAV)",
            field="input",
            found="av not installed",
            required="uv sync --extra m4a",
        ) from exc
    return av


def _decoder_id(av: Any) -> str:
    codec = av.library_versions.get("libavcodec", ())
    return f"pyav {av.__version__} (libavcodec {'.'.join(str(v) for v in codec)})"


def decode_to_wav(path: Path | str, limits: Limits) -> DecodedAudio:
    """Decode the first audio stream of an ``.m4a`` file into float32 WAV bytes."""
    file = Path(path)
    size = file.stat().st_size
    if size == 0:
        raise _refuse("E-AUDIO-EMPTY", "file is empty", field="file", found=0, required="> 0")
    if size > limits.max_wav_bytes:
        raise _refuse(
            "E-AUDIO-TOO-LARGE",
            "compressed file exceeds the byte limit",
            field="file",
            found=size,
            required=f"<= {limits.max_wav_bytes}",
        )
    av = _import_av()
    source = file.read_bytes()
    digest = "sha256:" + hashlib.sha256(source).hexdigest()
    try:
        with av.open(str(file), mode="r", format=CONTAINER) as container:
            if not container.streams.audio:
                raise _refuse(
                    "E-AUDIO-DECODE", "no audio stream", field="container", found=file.name
                )
            stream = container.streams.audio[0]
            codec = str(stream.codec_context.name)
            if codec not in CODECS:
                raise _refuse(
                    "E-AUDIO-UNSUPPORTED-FORMAT",
                    "compressed audio codec is not supported",
                    field="codec",
                    found=codec,
                    required=list(CODECS),
                )
            channels = int(stream.codec_context.channels)
            rate = int(stream.codec_context.sample_rate)
            if not 1 <= channels <= limits.max_channels:
                raise _refuse(
                    "E-AUDIO-CHANNELS",
                    "channel count outside the configured limit",
                    field="channels",
                    found=channels,
                    required=f"1..{limits.max_channels}",
                )
            if rate <= 0:
                raise _refuse("E-AUDIO-RATE", "no sample rate", field="sample_rate", found=rate)
            max_frames = int(limits.max_duration_s * rate)
            resampler = av.AudioResampler(format="fltp")
            chunks: list[NDArray[np.float32]] = []
            total = 0
            for frame in container.decode(stream):
                for out in resampler.resample(frame):
                    block = np.asarray(out.to_ndarray(), dtype=np.float32)
                    total += int(block.shape[1])
                    if total > max_frames:
                        raise _refuse(
                            "E-AUDIO-TOO-LONG",
                            "decoded duration exceeds the configured limit",
                            field="duration_s",
                            found=f"> {limits.max_duration_s}",
                            required=f"<= {limits.max_duration_s}",
                        )
                    chunks.append(block)
            for out in resampler.resample(None):
                block = np.asarray(out.to_ndarray(), dtype=np.float32)
                total += int(block.shape[1])
                chunks.append(block)
    except AudioRefused:
        raise
    except av.FFmpegError as exc:
        raise _refuse(
            "E-AUDIO-DECODE", f"could not decode: {exc}", field="file", found=file.name
        ) from exc
    if total == 0:
        raise _refuse("E-AUDIO-DECODE", "no audio samples decoded", field="file", found=file.name)
    samples = np.concatenate(chunks, axis=1)
    if samples.shape[0] != channels:
        raise _refuse(
            "E-AUDIO-DECODE", "decoded channel count changed", field="channels", found=file.name
        )
    return DecodedAudio(
        wav_bytes=float32_wav_bytes(samples, rate),
        source_sha256=digest,
        codec=codec,
        decoder=_decoder_id(av),
        sample_rate_hz=rate,
        channels=channels,
        frame_count=int(samples.shape[1]),
    )
