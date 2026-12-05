"""Generate ``fixtures/signals/`` and ``expected.json`` (task T024).

The expectations are derived analytically here, independently of PARE's DSP code (Principle V):
frame counts from the framing formula, the expected FFT bin ``round(f / 31.25)``, and the expected
Mel band from an HTK triangle evaluated at the tone frequency (written out again in this file, not
imported from ``pare.features``). The WAV writer is also local, so the fixtures do not depend on the
loader they are used to test.

Usage: ``python -m pare.tools.make_signal_fixtures [--out fixtures/signals]``
"""

from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path
from typing import Any

import numpy as np

SR = 16000
WIN = 400
HOP = 160
NFFT = 512
N_MELS = 80
F_MIN = 0.0
F_MAX = 8000.0
DBFS_6 = 10 ** (-6 / 20)  # -6 dBFS amplitude
DBFS_12 = 10 ** (-12 / 20)


# --- independent analytic expectations ---------------------------------------------------------
def frames_for(n: int) -> tuple[int, int]:
    """Frame count and end padding: T = 1 if N <= 400 else 1 + ceil((N - 400) / 160)."""
    t = 1 if n <= WIN else 1 + math.ceil((n - WIN) / HOP)
    padded = WIN + (t - 1) * HOP - n
    return t, padded


def _hz_to_mel(f: float) -> float:
    return 2595.0 * math.log10(1.0 + f / 700.0)


def _mel_to_hz(m: float) -> float:
    return 700.0 * (10 ** (m / 2595.0) - 1.0)


def mel_triangle_weights(f: float) -> list[float]:
    """Weight of each HTK unit-peak triangle at frequency ``f`` (continuous)."""
    lo, hi = _hz_to_mel(F_MIN), _hz_to_mel(F_MAX)
    points = [_mel_to_hz(lo + (hi - lo) * i / (N_MELS + 1)) for i in range(N_MELS + 2)]
    weights = []
    for m in range(N_MELS):
        left, centre, right = points[m], points[m + 1], points[m + 2]
        if left <= f <= centre:
            w = (f - left) / (centre - left)
        elif centre < f <= right:
            w = (right - f) / (right - centre)
        else:
            w = 0.0
        weights.append(w)
    return weights


def expected_mel_band(f: float) -> tuple[int, bool]:
    """Band whose triangle is highest at ``f``; unambiguous when it beats the runner-up by 0.2."""
    w = mel_triangle_weights(f)
    order = sorted(range(N_MELS), key=lambda m: w[m], reverse=True)
    return order[0], (w[order[0]] - w[order[1]]) >= 0.2


# --- local WAV writer (RIFF/WAVE, PCM int or IEEE float) -------------------------------------
def write_wav(
    path: Path, samples: np.ndarray, rate: int, *, bits: int = 16, fmt: str = "pcm"
) -> None:
    """``samples`` float in [-1, 1], shape (frames,) or (frames, channels)."""
    data2d = samples.reshape(len(samples), -1)
    channels = data2d.shape[1]
    if fmt == "float":
        tag = 3
        payload = data2d.astype("<f4" if bits == 32 else "<f8").tobytes()
    else:
        tag = 1
        if bits == 16:
            payload = np.clip(np.rint(data2d * 32767), -32768, 32767).astype("<i2").tobytes()
        elif bits == 24:
            ints = np.clip(np.rint(data2d * 8388607), -8388608, 8388607).astype("<i4")
            raw = ints.reshape(-1).view(np.uint8).reshape(-1, 4)[:, :3]
            payload = raw.tobytes()
        elif bits == 8:
            payload = (np.clip(np.rint(data2d * 127), -128, 127) + 128).astype(np.uint8).tobytes()
        else:
            raise ValueError(bits)
    block = channels * bits // 8
    fmt_chunk = struct.pack("<HHIIHH", tag, channels, rate, rate * block, block, bits)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt_chunk)) + fmt_chunk
    body += b"data" + struct.pack("<I", len(payload)) + payload
    if len(payload) % 2:
        body += b"\x00"
    path.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)


def _tone(freq: float, seconds: float, amp: float, rate: int = SR) -> np.ndarray:
    n = round(seconds * rate)
    return amp * np.sin(2 * np.pi * freq * np.arange(n) / rate)


def _sweep(f0: float, f1: float, seconds: float, amp: float, rate: int = SR) -> np.ndarray:
    n = round(seconds * rate)
    t = np.arange(n) / rate
    phase = 2 * np.pi * (f0 * t + (f1 - f0) * t * t / (2 * seconds))
    return amp * np.sin(phase)


def generate(out: Path) -> dict[str, Any]:
    out.mkdir(parents=True, exist_ok=True)
    expected: dict[str, Any] = {
        "generator": "pare.tools.make_signal_fixtures",
        "reference": {
            "sample_rate_hz": SR,
            "win": WIN,
            "hop": HOP,
            "n_fft": NFFT,
            "n_mels": N_MELS,
        },
        "files": {},
    }

    def add(name: str, samples: np.ndarray, rate: int = SR, **extra: Any) -> None:
        bits = extra.pop("bits", 16)
        fmt = extra.pop("fmt", "pcm")
        write_wav(out / name, samples, rate, bits=bits, fmt=fmt)
        n_in = samples.shape[0]
        n16 = n_in if rate == SR else math.ceil(n_in * SR / rate)
        frames, padded = frames_for(n16)
        expected["files"][name] = {
            "sample_rate_hz": rate,
            "channels": 1 if samples.ndim == 1 else samples.shape[1],
            "bits": bits,
            "format": fmt,
            "frames_in": n_in,
            "samples_16k": n16,
            "duration_s": f"{n_in / rate:.6f}",
            "n_frames": frames,
            "padded_samples_at_end": padded,
            **extra,
        }

    for freq in (250, 500, 1000, 2000, 4000):
        band, unambiguous = expected_mel_band(freq)
        add(
            f"tone-{freq}hz-1s.wav",
            _tone(freq, 1.0, DBFS_6),
            kind="tone",
            freq_hz=freq,
            expected_fft_bin=round(freq / (SR / NFFT)),
            expected_mel_band=band,
            mel_band_unambiguous=unambiguous,
        )
    add("sweep-100-7000hz-2s.wav", _sweep(100, 7000, 2.0, DBFS_6), kind="sweep", f0=100, f1=7000)
    impulse = np.zeros(SR)
    impulse[SR // 2] = 1.0
    add("impulse-0.5s.wav", impulse, kind="impulse", impulse_sample=SR // 2)
    add("silence-1s.wav", np.zeros(SR), kind="silence")
    two = _tone(440, 1.0, DBFS_12) + _tone(3000, 1.0, DBFS_12)
    add(
        "two-tone-440-3000hz.wav",
        two,
        kind="two_tone",
        freqs_hz=[440, 3000],
        expected_fft_bins=[round(440 / 31.25), round(3000 / 31.25)],
        expected_mel_bands=[expected_mel_band(440)[0], expected_mel_band(3000)[0]],
    )
    for n in (399, 400, 561):
        add(f"clip-{n}-samples.wav", _tone(1000, n / SR, DBFS_6), kind="framing_edge")
    stereo = np.stack(
        [_sweep(100, 7000, 1.0, DBFS_6, 44100), _sweep(100, 7000, 1.0, DBFS_12, 44100)], axis=1
    )
    add("sweep-stereo-44k1.wav", stereo, 44100, kind="stereo_resample", up=160, down=441)
    add(
        "tone-1000hz-8k.wav",
        _tone(1000, 1.0, DBFS_6, 8000),
        8000,
        kind="tone_resample",
        freq_hz=1000,
        expected_fft_bin=32,
        up=2,
        down=1,
    )
    add("tone-1000hz-24bit.wav", _tone(1000, 1.0, DBFS_6), bits=24, kind="tone_24bit")
    add(
        "tone-1000hz-float32.wav",
        _tone(1000, 1.0, DBFS_6),
        bits=32,
        fmt="float",
        kind="tone_float32",
    )
    (out / "expected.json").write_text(
        json.dumps(expected, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return expected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="generate PARE signal fixtures")
    parser.add_argument("--out", type=Path, default=Path("fixtures/signals"))
    args = parser.parse_args(argv)
    result = generate(args.out)
    print(f"wrote {len(result['files'])} fixtures to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
