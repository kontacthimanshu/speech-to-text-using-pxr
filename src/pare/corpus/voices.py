"""Voice profiles (data-model §8): licence, rights status, identity group, capabilities."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pare.corpus._paths import configs_root
from pare.errors import ConfigError

_STRICT = ConfigDict(extra="forbid", frozen=True)


class VoiceCapabilities(BaseModel):
    model_config = _STRICT
    phoneme_input: bool = False
    ssml: bool = False
    rate: bool = False
    pitch: bool = False
    seed: bool = False
    alignment_output: bool = False


class VoiceProfile(BaseModel):
    model_config = _STRICT
    voice_id: str = Field(min_length=3)
    provider: Literal["piper", "espeak-ng", "human", "fake", "noise"]
    base_model_id: str
    identity_group: str
    language: str
    accent: str
    licence: str = Field(min_length=1)
    attribution: str = ""
    rights_ref: str
    rights_status: Literal["approved", "pending", "rejected"]
    engine: dict[str, Any] = Field(default_factory=dict)
    capabilities: VoiceCapabilities = VoiceCapabilities()
    #: FR-224 held-out voice: only produces samples of this role and is never a reference voice.
    fixed_role: Literal["validation", "test"] | None = None
    #: Shared fine-tuning ancestry (research R2-003), for Phase 3's independence analysis.
    lineage_base: str | None = None

    @property
    def approved(self) -> bool:
        return self.rights_status == "approved"


def load_voice_file(path: Path) -> list[VoiceProfile]:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    provider = raw.get("provider")
    try:
        return [VoiceProfile.model_validate({"provider": provider, **v}) for v in raw["voices"]]
    except (KeyError, ValidationError) as exc:
        raise ConfigError(
            "E-CONFIG-INVALID",
            f"invalid voice file: {exc}",
            field=path.name,
            found="voices",
            required="data-model §8",
        ) from exc


def load_voices(directory: Path | None = None) -> dict[str, VoiceProfile]:
    """All voice profiles under ``configs/voices`` (or ``directory``), keyed by ``voice_id``."""
    root = directory or configs_root() / "voices"
    voices: dict[str, VoiceProfile] = {}
    for path in sorted(root.glob("*.toml")):
        for voice in load_voice_file(path):
            if voice.voice_id in voices:
                raise ConfigError(
                    "E-CONFIG-INVALID",
                    "duplicate voice_id",
                    found=voice.voice_id,
                    required="unique voice ids",
                )
            voices[voice.voice_id] = voice
    return voices
