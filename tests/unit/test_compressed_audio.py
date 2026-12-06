"""``.m4a`` input decoding (pare.audio.compressed).

An ``.m4a`` is decoded once, at its own sample rate and channel count, into a float32 WAV, so the
unchanged Phase 1 WAV validation and normalisation (downmix, resampling) apply to it exactly as to
any WAV. The decoder is bounded: size before opening, the container is forced to MP4/M4A, the codec
must be AAC or ALAC, and decoding stops at the duration and channel limits."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.audio import load_wav_bytes
from pare.config.limits import Limits
from pare.errors import AudioRefused, ConfigError

pytestmark = pytest.mark.m4a

RATE = 44100


def _tone(seconds: float = 1.0, channels: int = 2) -> np.ndarray:
    t = np.arange(int(RATE * seconds)) / RATE
    rows = [0.4 * np.sin(2 * np.pi * (300 + 200 * c) * t * (1 + t)) for c in range(channels)]
    return np.stack(rows).astype(np.float32)


def test_aac_decodes_to_a_float_wav_at_its_own_rate_and_channels(
    tmp_path: Path, make_m4a: Any
) -> None:
    from pare.audio.compressed import decode_to_wav

    x = _tone(1.0, channels=2)
    path = make_m4a(tmp_path / "chirp.m4a", x, RATE)
    decoded = decode_to_wav(path, Limits())
    assert decoded.source_sha256 == "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    assert decoded.codec == "aac"
    assert decoded.decoder.startswith("pyav ")
    wav = load_wav_bytes(decoded.wav_bytes, Limits())
    assert wav.info.format_tag == "ieee_float"
    assert (wav.info.channels, wav.info.sample_rate_hz) == (2, RATE)
    n = x.shape[1]
    got = wav.samples.T  # (channels, frames)
    assert n <= got.shape[-1] <= n + 2048  # AAC priming and the last frame's padding
    # Same signal, up to the encoder delay: the best lag gives a near-perfect match.
    ref = x[0, 4096 : n - 4096]
    scores = [
        float(np.corrcoef(ref, got[0, 4096 + k : n - 4096 + k])[0, 1]) for k in range(0, 2049)
    ]
    assert max(scores) > 0.99


def test_mono_aac(tmp_path: Path, make_m4a: Any) -> None:
    from pare.audio.compressed import decode_to_wav

    path = make_m4a(tmp_path / "mono.m4a", _tone(0.5, channels=1), RATE)
    wav = load_wav_bytes(decode_to_wav(path, Limits()).wav_bytes, Limits())
    assert wav.info.channels == 1


def test_empty_file_is_refused(tmp_path: Path) -> None:
    from pare.audio.compressed import decode_to_wav

    path = tmp_path / "empty.m4a"
    path.write_bytes(b"")
    with pytest.raises(AudioRefused) as err:
        decode_to_wav(path, Limits())
    assert err.value.code == "E-AUDIO-EMPTY"


def test_size_is_checked_before_decoding(tmp_path: Path, make_m4a: Any) -> None:
    from pare.audio.compressed import decode_to_wav

    path = make_m4a(tmp_path / "a.m4a", _tone(1.0), RATE)
    with pytest.raises(AudioRefused) as err:
        decode_to_wav(path, Limits(max_wav_bytes=1024))
    assert err.value.code == "E-AUDIO-TOO-LARGE"


def test_decoding_stops_at_the_duration_limit(tmp_path: Path, make_m4a: Any) -> None:
    from pare.audio.compressed import decode_to_wav

    path = make_m4a(tmp_path / "long.m4a", _tone(2.0), RATE)
    with pytest.raises(AudioRefused) as err:
        decode_to_wav(path, Limits(max_duration_s=0.5))
    assert err.value.code == "E-AUDIO-TOO-LONG"


def test_channel_limit(tmp_path: Path, make_m4a: Any) -> None:
    from pare.audio.compressed import decode_to_wav

    path = make_m4a(tmp_path / "st.m4a", _tone(0.5, channels=2), RATE)
    with pytest.raises(AudioRefused) as err:
        decode_to_wav(path, Limits(max_channels=1))
    assert err.value.code == "E-AUDIO-CHANNELS"


@pytest.mark.parametrize("payload", [b"not an mp4 container at all" * 10, b"\x00" * 64])
def test_garbage_is_refused(tmp_path: Path, payload: bytes) -> None:
    from pare.audio.compressed import decode_to_wav

    path = tmp_path / "junk.m4a"
    path.write_bytes(payload)
    with pytest.raises(AudioRefused) as err:
        decode_to_wav(path, Limits())
    assert err.value.code == "E-AUDIO-DECODE"


def test_truncated_file_is_refused(tmp_path: Path, make_m4a: Any) -> None:
    from pare.audio.compressed import decode_to_wav

    path = make_m4a(tmp_path / "t.m4a", _tone(1.0), RATE)
    path.write_bytes(path.read_bytes()[: path.stat().st_size // 3])
    with pytest.raises(AudioRefused) as err:
        decode_to_wav(path, Limits())
    assert err.value.code == "E-AUDIO-DECODE"


def test_a_codec_other_than_aac_or_alac_is_refused(tmp_path: Path, make_m4a: Any) -> None:
    from pare.audio.compressed import decode_to_wav

    path = make_m4a(tmp_path / "pcm.m4a", _tone(0.3), RATE, codec="pcm_s16le", container="mov")
    with pytest.raises(AudioRefused) as err:
        decode_to_wav(path, Limits())
    assert err.value.code == "E-AUDIO-UNSUPPORTED-FORMAT"
    assert err.value.found == "pcm_s16le"


def test_missing_decoder_is_a_config_error(
    tmp_path: Path, make_m4a: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from pare.audio.compressed import decode_to_wav

    path = make_m4a(tmp_path / "a.m4a", _tone(0.3), RATE)
    monkeypatch.setitem(sys.modules, "av", None)  # makes ``import av`` raise ImportError
    with pytest.raises(ConfigError) as err:
        decode_to_wav(path, Limits())
    assert err.value.code == "E-AUDIO-DECODER-MISSING"
    assert "uv sync --extra m4a" in str(err.value.required)
