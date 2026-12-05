"""Generate ``fixtures/wav-malformed/`` and its ``manifest.json`` (task T025).

Each file is built byte-by-byte here so the expected refusal is known by construction, and the
manifest maps file -> expected refusal code (data-model §1 validation order).

Usage: ``python -m pare.tools.make_malformed_wav [--out fixtures/wav-malformed]``
"""

from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path


def _fmt(tag: int, channels: int, rate: int, bits: int, *, extra: bytes = b"") -> bytes:
    block = max(1, channels * bits // 8)
    body = struct.pack("<HHIIHH", tag, channels, rate, rate * block, block, bits) + extra
    return b"fmt " + struct.pack("<I", len(body)) + body


def _data(payload: bytes, declared: int | None = None) -> bytes:
    size = len(payload) if declared is None else declared
    return b"data" + struct.pack("<I", size) + payload


def _riff(*chunks: bytes, magic: bytes = b"RIFF", declared: int | None = None) -> bytes:
    body = b"WAVE" + b"".join(chunks)
    return magic + struct.pack("<I", len(body) if declared is None else declared) + body


def _pcm16_silence(frames: int, channels: int = 1) -> bytes:
    return b"\x00\x00" * frames * channels


def build() -> dict[str, tuple[bytes, str]]:
    one_second = _pcm16_silence(16000)
    good_fmt = _fmt(1, 1, 16000, 16)
    float_nan = struct.pack("<4f", 0.0, 0.1, float("nan"), 0.2)
    float_inf = struct.pack("<4f", 0.0, float("inf"), 0.1, 0.2)
    long_8bit = b"\x80" * (41 * 8000)  # 41 s of 8 kHz unsigned 8-bit silence
    return {
        "empty.wav": (b"", "E-AUDIO-EMPTY"),
        "truncated-header.wav": (_riff(good_fmt, _data(one_second))[:20], "E-AUDIO-TRUNCATED"),
        "wrong-riff-magic.wav": (
            _riff(good_fmt, _data(one_second), magic=b"RIFX"),
            "E-AUDIO-NOT-RIFF",
        ),
        "data-before-fmt.wav": (_riff(_data(one_second), good_fmt), "E-AUDIO-CHUNK-ORDER"),
        "chunk-size-beyond-eof.wav": (
            _riff(good_fmt, _data(one_second[:3200], declared=320000)),
            "E-AUDIO-TRUNCATED",
        ),
        "zero-length-data.wav": (_riff(good_fmt, _data(b"")), "E-AUDIO-NO-DATA"),
        "data-not-block-aligned.wav": (
            _riff(good_fmt, _data(b"\x00" * 3201)),
            "E-AUDIO-BLOCK-ALIGN",
        ),
        "alaw.wav": (
            _riff(_fmt(6, 1, 8000, 8), _data(b"\xd5" * 800)),
            "E-AUDIO-UNSUPPORTED-FORMAT",
        ),
        "mulaw.wav": (
            _riff(_fmt(7, 1, 8000, 8), _data(b"\xff" * 800)),
            "E-AUDIO-UNSUPPORTED-FORMAT",
        ),
        "adpcm.wav": (
            _riff(_fmt(2, 1, 16000, 4, extra=b"\x02\x00\xf4\x07"), _data(b"\x00" * 512)),
            "E-AUDIO-UNSUPPORTED-FORMAT",
        ),
        "pcm-12bit.wav": (
            _riff(_fmt(1, 1, 16000, 12), _data(b"\x00" * 3200)),
            "E-AUDIO-UNSUPPORTED-FORMAT",
        ),
        "channels-9.wav": (
            _riff(_fmt(1, 9, 16000, 16), _data(b"\x00" * 18 * 100)),
            "E-AUDIO-CHANNELS",
        ),
        "rate-4000.wav": (_riff(_fmt(1, 1, 4000, 16), _data(b"\x00" * 800)), "E-AUDIO-RATE"),
        "rate-384000.wav": (_riff(_fmt(1, 1, 384000, 16), _data(b"\x00" * 800)), "E-AUDIO-RATE"),
        # A 32-bit RIFF size field cannot declare 10 GiB; the largest declarable size (~4 GiB) in a
        # 1 KiB file exercises the same rule: refuse from the header, before any allocation.
        "declares-4gib.wav": (
            _riff(good_fmt, _data(b"\x00" * 900, declared=0xFFFFFFF0)),
            "E-AUDIO-TOO-LARGE",
        ),
        "duration-41s.wav": (_riff(_fmt(1, 1, 8000, 8), _data(long_8bit)), "E-AUDIO-TOO-LONG"),
        "float32-nan.wav": (_riff(_fmt(3, 1, 16000, 32), _data(float_nan)), "E-AUDIO-NONFINITE"),
        "float32-inf.wav": (_riff(_fmt(3, 1, 16000, 32), _data(float_inf)), "E-AUDIO-NONFINITE"),
    }


def generate(out: Path) -> dict[str, str]:
    out.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, str] = {}
    for name, (data, code) in build().items():
        (out / name).write_bytes(data)
        manifest[name] = code
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="generate malformed WAV fixtures")
    parser.add_argument("--out", type=Path, default=Path("fixtures/wav-malformed"))
    args = parser.parse_args(argv)
    manifest = generate(args.out)
    print(f"wrote {len(manifest)} malformed WAV fixtures to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
