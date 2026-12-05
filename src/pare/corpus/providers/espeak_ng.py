"""eSpeak NG formant synthesiser adapter (research R-008), phoneme input via ``[[...]]``."""

from __future__ import annotations

import shutil
from collections.abc import Mapping

from pare.corpus.phonetics import PhonemeInventory, load_inventory
from pare.corpus.providers._engine import (
    OUT,
    Runner,
    engine_version,
    require_executable,
    run_engine,
)
from pare.corpus.providers.base import (
    PermanentProviderError,
    ProviderCapabilities,
    SynthesisRequest,
    SynthesisResult,
)
from pare.corpus.voices import VoiceProfile, load_voices

BASE_WPM = 175
BASE_PITCH = 50
PITCH_PER_SEMITONE = 4


class EspeakNgProvider:
    provider_id = "espeak-ng"

    def __init__(
        self,
        executable: str | None = None,
        voices: Mapping[str, VoiceProfile] | None = None,
        inventory: PhonemeInventory | None = None,
        runner: Runner | None = None,
    ) -> None:
        self.executable = executable or shutil.which("espeak-ng")
        registry = voices if voices is not None else load_voices()
        self._voices = {k: v for k, v in registry.items() if v.provider == "espeak-ng"}
        self._inventory = inventory or load_inventory()
        self._runner = runner
        self._version: str | None = None

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(self.provider_id, phoneme_input=True, rate=True, pitch=True)

    def list_voices(self) -> list[VoiceProfile]:
        return list(self._voices.values())

    def synthesize(self, req: SynthesisRequest, *, timeout_s: float) -> SynthesisResult:
        voice = self._voices.get(req.voice_id)
        if voice is None:
            raise PermanentProviderError(
                "E-PROVIDER-PERMANENT",
                "unknown eSpeak NG voice",
                field="voice_id",
                found=req.voice_id,
                required="an espeak-ng:* voice in configs/voices",
            )
        exe = require_executable(self.executable, "espeak-ng")
        wpm = round(BASE_WPM * req.rate)
        pitch = min(99, max(0, round(BASE_PITCH + PITCH_PER_SEMITONE * req.pitch_semitones)))
        recorded = [
            "-v",
            str(voice.engine["voice"]),
            "-s",
            str(wpm),
            "-p",
            str(pitch),
            "-w",
            OUT,
            "--stdin",
        ]
        text = f"[[{self._inventory.to_espeak(req.phonemes)}]]" if req.phonemes else req.text
        wav = run_engine(
            self._runner, [exe, *recorded], text.encode("utf-8"), timeout_s, "espeak-ng"
        )
        if self._version is None:
            self._version = engine_version(self._runner, exe)
        return SynthesisResult(wav, self.provider_id, voice.base_model_id, self._version, recorded)
