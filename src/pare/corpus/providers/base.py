"""Provider-neutral synthesis port (contracts/python-api.md ``pare.corpus``, research R-008)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Protocol, runtime_checkable

from pare.corpus.voices import VoiceProfile
from pare.errors import PermanentProviderError, QuotaExceeded, TransientProviderError
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes

__all__ = [
    "PermanentProviderError",
    "ProviderCapabilities",
    "QuotaExceeded",
    "SynthesisProvider",
    "SynthesisRequest",
    "SynthesisResult",
    "TransientProviderError",
]


@dataclass(frozen=True)
class ProviderCapabilities:
    provider_id: str
    phoneme_input: bool = False
    ssml: bool = False
    rate: bool = False
    pitch: bool = False
    seed: bool = False
    alignment_output: bool = False
    network: bool = False
    cost_per_request: float = 0.0


@dataclass(frozen=True)
class SynthesisRequest:
    """Provider-neutral request; its canonical JSON hash keys the cache."""

    text: str
    voice_id: str
    rate: float = 1.0
    pitch_semitones: float = 0.0
    phonemes: tuple[str, ...] | None = None
    seed: int | None = None
    #: Piper sampling noise (R2-005); omitted from the canonical form when unset, so Phase 1
    #: request hashes and caches are unchanged.
    noise_scale: float | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["phonemes"] = list(self.phonemes) if self.phonemes is not None else None
        data["rate"] = float(self.rate)
        data["pitch_semitones"] = float(self.pitch_semitones)
        if self.noise_scale is None:
            del data["noise_scale"]
        else:
            data["noise_scale"] = float(self.noise_scale)
        return data

    @property
    def sha256(self) -> str:
        return sha256_bytes(canonical_json(self.to_dict()))


@dataclass(frozen=True)
class SynthesisResult:
    wav_bytes: bytes = field(repr=False)
    provider_id: str
    provider_model: str
    engine_version: str
    engine_args: list[str]
    unsupported: tuple[str, ...] = ()
    alignments: list[tuple[str, float, float]] | None = None


@runtime_checkable
class SynthesisProvider(Protocol):
    provider_id: str

    def capabilities(self) -> ProviderCapabilities: ...

    def list_voices(self) -> list[VoiceProfile]: ...

    def synthesize(self, req: SynthesisRequest, *, timeout_s: float) -> SynthesisResult: ...
