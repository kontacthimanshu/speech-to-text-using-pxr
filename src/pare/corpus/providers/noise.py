"""Seeded non-speech generator (research R2-009): white, pink, brown noise and (near-)silence.

Not a speech engine: the request text names the noise kind and the request seed fixes the signal,
so generation is byte-deterministic. Clips are 1 s at 16 kHz, peak 0.1 (about -20 dBFS).
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
from numpy.typing import NDArray

from pare.audio.encode import pcm16_wav_bytes
from pare.corpus.providers.base import (
    PermanentProviderError,
    ProviderCapabilities,
    SynthesisRequest,
    SynthesisResult,
)
from pare.corpus.voices import VoiceProfile, load_voices

RATE_HZ = 16000
VERSION = "pare-noise/1"
KINDS = ("white", "pink", "brown", "silence", "near_silence")


def noise_signal(kind: str, seed: int, seconds: float = 1.0) -> NDArray[np.float64]:
    n = int(seconds * RATE_HZ)
    rng = np.random.default_rng(seed)
    if kind == "silence":
        return np.zeros(n)
    if kind == "near_silence":
        return rng.normal(scale=1e-4, size=n)
    white = rng.normal(size=n)
    if kind == "white":
        x = white
    elif kind == "pink":
        spec = np.fft.rfft(white)
        freqs = np.fft.rfftfreq(n, 1 / RATE_HZ)
        spec[1:] /= np.sqrt(freqs[1:])
        spec[0] = 0.0
        x = np.fft.irfft(spec, n)
    elif kind == "brown":
        x = np.cumsum(white)
        x -= x.mean()
    else:
        raise ValueError(kind)
    out: NDArray[np.float64] = 0.1 * x / (float(np.max(np.abs(x))) or 1.0)
    return out


class NoiseProvider:
    provider_id = "noise"

    def __init__(self, voices: Mapping[str, VoiceProfile] | None = None) -> None:
        registry = voices if voices is not None else load_voices()
        self._voices = {k: v for k, v in registry.items() if v.provider == "noise"}

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(self.provider_id, seed=True)

    def list_voices(self) -> list[VoiceProfile]:
        return list(self._voices.values())

    def synthesize(self, req: SynthesisRequest, *, timeout_s: float) -> SynthesisResult:
        voice = self._voices.get(req.voice_id)
        kind = req.text.strip().lower().replace(" ", "_")
        if voice is None or kind not in KINDS:
            raise PermanentProviderError(
                "E-PROVIDER-PERMANENT",
                "unknown noise voice or kind",
                field="request",
                found=f"{req.voice_id} {req.text}",
                required=f"a noise:* voice and one of {', '.join(KINDS)}",
            )
        seed = 0 if req.seed is None else req.seed
        wav = pcm16_wav_bytes(noise_signal(kind, seed), RATE_HZ)
        args = [kind, str(seed)]
        return SynthesisResult(wav, self.provider_id, voice.base_model_id, VERSION, args)
