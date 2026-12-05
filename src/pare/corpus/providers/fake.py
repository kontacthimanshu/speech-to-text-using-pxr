"""Deterministic tone provider - a test double; never generated-speech evidence (R-008)."""

from __future__ import annotations

import hashlib
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import numpy as np

from pare.audio.encode import pcm16_wav_bytes
from pare.corpus.providers.base import (
    PermanentProviderError,
    ProviderCapabilities,
    QuotaExceeded,
    SynthesisRequest,
    SynthesisResult,
    TransientProviderError,
)
from pare.corpus.voices import VoiceProfile, load_voices

RATE_HZ = 16000
VERSION = "pare-fake-tones/1"


class FakeProvider:
    """Scripted faults: ``faults[text]`` lists per-call outcomes (``ok``, ``transient``,
    ``timeout``, ``permanent``, ``quota``, ``silent``, ``clipped``, ``short``)."""

    def __init__(
        self,
        provider_id: str = "fake",
        *,
        voices: Mapping[str, VoiceProfile] | None = None,
        faults: Mapping[str, Sequence[str]] | None = None,
        delay_s: float = 0.0,
        clock: Any = None,
        on_call: Callable[[int], None] | None = None,
    ) -> None:
        self.provider_id = provider_id
        registry = voices if voices is not None else load_voices()
        self._voices = {k: v for k, v in registry.items() if v.provider == "fake"}
        self._faults = {k: list(v) for k, v in (faults or {}).items()}
        self._delay = delay_s
        self._clock = clock
        self._on_call = on_call
        self._lock = threading.Lock()
        self.calls: list[SynthesisRequest] = []
        self.call_times: list[float] = []
        self.in_flight = 0
        self.max_in_flight = 0

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(self.provider_id, rate=True, pitch=True, seed=True)

    def list_voices(self) -> list[VoiceProfile]:
        return list(self._voices.values())

    def synthesize(self, req: SynthesisRequest, *, timeout_s: float) -> SynthesisResult:
        with self._lock:
            self.calls.append(req)
            count = len(self.calls)
            self.call_times.append(self._clock.now() if self._clock else time.monotonic())
            self.in_flight += 1
            self.max_in_flight = max(self.max_in_flight, self.in_flight)
            script = self._faults.get(req.text)
            outcome = script.pop(0) if script else "ok"
        try:
            if self._on_call is not None:
                self._on_call(count)
            if self._delay:
                time.sleep(self._delay)
            return self._render(req, outcome)
        finally:
            with self._lock:
                self.in_flight -= 1

    def _render(self, req: SynthesisRequest, outcome: str) -> SynthesisResult:
        if outcome in ("transient", "timeout"):
            raise TransientProviderError(
                "E-PROVIDER-TRANSIENT",
                f"scripted {outcome}",
                field="provider",
                found=self.provider_id,
            )
        if outcome == "permanent":
            raise PermanentProviderError(
                "E-PROVIDER-PERMANENT",
                "scripted permanent failure",
                field="provider",
                found=self.provider_id,
            )
        if outcome == "quota":
            raise QuotaExceeded(
                "E-PROVIDER-QUOTA",
                "scripted quota exhaustion",
                field="provider",
                found=self.provider_id,
            )
        voice = self._voices.get(req.voice_id)
        if voice is None:
            raise PermanentProviderError(
                "E-PROVIDER-PERMANENT",
                "unknown voice",
                field="voice_id",
                found=req.voice_id,
                required="a fake:* voice",
            )
        samples = _tones(req, float(voice.engine.get("base_hz", 200.0)))
        if outcome == "silent":
            samples = np.zeros_like(samples)
        elif outcome == "clipped":
            samples = np.clip(samples * 12.0, -1.0, 0.999)
        elif outcome == "short":
            samples = samples[: RATE_HZ // 20]
        args = [
            "--base-hz",
            f"{voice.engine.get('base_hz', 200.0)}",
            "--rate",
            f"{req.rate}",
            "--pitch",
            f"{req.pitch_semitones}",
        ]
        return SynthesisResult(
            pcm16_wav_bytes(samples, RATE_HZ), self.provider_id, voice.base_model_id, VERSION, args
        )


def _tones(req: SynthesisRequest, base_hz: float) -> np.ndarray:
    """One harmonic segment per character; deterministic in the request."""
    digest = hashlib.sha256(req.sha256.encode()).digest()
    pitch = base_hz * 2 ** (req.pitch_semitones / 12)
    seg = max(1, int(RATE_HZ * 0.06 / max(req.rate, 0.1)))
    lead = int(RATE_HZ * 0.08)
    pieces = [np.zeros(lead)]
    for i, ch in enumerate(req.text):
        if ch == " ":
            pieces.append(np.zeros(seg // 2))
            continue
        f0 = pitch * (1 + (ord(ch) % 13) / 24)
        t = np.arange(seg) / RATE_HZ
        tone = sum(
            np.sin(2 * np.pi * f0 * k * t + digest[(i + k) % 32] / 40) / k for k in (1, 2, 3)
        )
        pieces.append(0.25 * tone * np.hanning(seg))
    pieces.append(np.zeros(lead))
    return np.concatenate(pieces)
