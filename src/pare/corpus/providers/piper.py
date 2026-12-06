"""Piper neural TTS adapter (research R-008): local ``piper`` executable, ONNX voice models."""

from __future__ import annotations

import shutil
from collections.abc import Mapping
from pathlib import Path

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

NOISE_SCALE = "0.667"
NOISE_W = "0.8"


class PiperProvider:
    provider_id = "piper"

    def __init__(
        self,
        executable: str | None = None,
        model_dir: Path | str | None = None,
        voices: Mapping[str, VoiceProfile] | None = None,
        runner: Runner | None = None,
    ) -> None:
        self.executable = executable or shutil.which("piper")
        self.model_dir = Path(model_dir) if model_dir is not None else Path("models") / "piper"
        registry = voices if voices is not None else load_voices()
        self._voices = {k: v for k, v in registry.items() if v.provider == "piper"}
        self._runner = runner
        self._version: str | None = None

    def capabilities(self) -> ProviderCapabilities:
        """Rate via ``--length-scale``; per-item ``--noise-scale`` comes from the request."""
        return ProviderCapabilities(self.provider_id, rate=True)

    def list_voices(self) -> list[VoiceProfile]:
        return list(self._voices.values())

    def synthesize(self, req: SynthesisRequest, *, timeout_s: float) -> SynthesisResult:
        voice = self._voices.get(req.voice_id)
        if voice is None:
            raise PermanentProviderError(
                "E-PROVIDER-PERMANENT",
                "unknown Piper voice",
                field="voice_id",
                found=req.voice_id,
                required="a piper:* voice in configs/voices",
            )
        exe = require_executable(self.executable, "piper")
        model = str(voice.engine["model"])
        length_scale = f"{1.0 / req.rate:.4g}"
        recorded = [
            "--model",
            model,
            "--output_file",
            OUT,
            "--speaker",
            str(voice.engine.get("speaker", 0)),
            "--length-scale",
            length_scale,
            "--noise-scale",
            NOISE_SCALE if req.noise_scale is None else f"{req.noise_scale:.4g}",
            "--noise-w",
            NOISE_W,
        ]
        argv = [exe, *recorded]
        argv[argv.index(model)] = str(self.model_dir / model)
        wav = run_engine(self._runner, argv, req.text.encode("utf-8"), timeout_s, "piper")
        if self._version is None:
            self._version = engine_version(self._runner, exe)
        unsupported = ["pitch"] + (["phonemes"] if req.phonemes else [])
        return SynthesisResult(
            wav, self.provider_id, voice.base_model_id, self._version, recorded, tuple(unsupported)
        )
