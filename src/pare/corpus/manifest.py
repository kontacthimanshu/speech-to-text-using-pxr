"""Generation manifests (data-model §9, contracts/corpus-manifest.md §1)."""

from __future__ import annotations

import json
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from pare.corpus.phonetics import load_inventory
from pare.corpus.textnorm import normalize_text
from pare.corpus.voices import VoiceProfile, load_voices
from pare.errors import ConfigError, CorpusRefused
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes

_STRICT = ConfigDict(extra="forbid", frozen=True)
ContextType = Literal["CV", "VC", "CVC", "cluster", "minimal_pair", "carrier", "sentence", "bare"]


class Budget(BaseModel):
    model_config = _STRICT
    max_requests: int = Field(ge=0)
    max_cost_units: float = Field(default=0.0, ge=0)
    max_wall_s: float = Field(default=float("inf"), gt=0)


class ExecutionSpec(BaseModel):
    model_config = _STRICT
    concurrency: int = Field(default=1, ge=1, le=8)
    timeout_s: float = Field(default=30.0, gt=0)
    max_attempts: int = Field(default=3, ge=1, le=10)
    max_requests_per_s: float = Field(default=5.0, gt=0)
    seed: int = 0


class VoiceRef(BaseModel):
    model_config = _STRICT
    voice_id: str
    identity_group: str


class Target(BaseModel):
    model_config = _STRICT
    target_id: str = Field(min_length=1)
    kind: Literal["word", "phone_context", "sentence", "non_speech"]
    text: str = Field(min_length=1)
    expected_phones: list[str] | None = None
    context_type: ContextType = "bare"
    carriers: list[str] = Field(default_factory=lambda: ["{w}"])
    expect_unsupported: bool = False
    #: With a role grid, restricts enrolled voices to this role's cells (OOV words split by word,
    #: research R2-009); fixed-role voices always use their own role.
    role: Literal["reference", "validation", "test"] | None = None
    normalized_text: str = ""

    @model_validator(mode="after")
    def _normalise(self) -> Target:
        object.__setattr__(self, "normalized_text", normalize_text(self.text))
        for carrier in self.carriers:
            if "{w}" not in carrier:
                raise ValueError(f"carrier {carrier!r} lacks the {{w}} placeholder")
        return self


class GridCell(BaseModel):
    """One declared synthesis cell with its split role (research R2-005, data-model §2).

    ``spare`` cells are synthesised but kept only to replace duplicates; ``voices`` restricts a
    cell to enrolled voices (no ``fixed_role``), held-out voices, or both. ``seed`` offsets the
    request seed for seed-capable providers (seeded noise).
    """

    model_config = _STRICT
    role: Literal["reference", "validation", "test"]
    rate: float = Field(default=1.0, gt=0)
    pitch_semitones: float = 0.0
    noise_scale: float | None = Field(default=None, ge=0)
    text_form: str = "{w}"
    spare: bool = False
    voices: Literal["all", "enrolled", "heldout"] = "all"
    seed: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _placeholder(self) -> GridCell:
        if "{w}" not in self.text_form:
            raise ValueError(f"text_form {self.text_form!r} lacks the {{w}} placeholder")
        return self

    def applies_to(self, fixed_role: str | None) -> bool:
        if fixed_role is None:
            return self.voices in ("all", "enrolled")
        return self.voices in ("all", "heldout") and self.role == fixed_role


class Variation(BaseModel):
    model_config = _STRICT
    realizations_per_target_voice: int = Field(default=1, ge=1)
    rate: list[float] = Field(default_factory=lambda: [1.0])
    pitch_semitones: list[float] = Field(default_factory=lambda: [0.0])
    noise_scale: list[float | None] = Field(default_factory=lambda: list[float | None]([None]))
    text_forms: list[str] = Field(default_factory=lambda: ["{w}"])
    grid: list[GridCell] | None = None


class AugmentationSpec(BaseModel):
    model_config = _STRICT
    kind: Literal["gain", "noise"]
    seed: int = 0
    gain_db: list[float] = Field(default_factory=list)
    snr_db: list[float] = Field(default_factory=list)
    noise_source: str = "white"

    def settings(self) -> list[dict[str, float]]:
        if self.kind == "gain":
            return [{"gain_db": g} for g in self.gain_db]
        return [{"snr_db": s} for s in self.snr_db]


class GenerationManifest(BaseModel):
    model_config = _STRICT
    schema_version: Literal[1]
    manifest_id: str = Field(min_length=1)
    manifest_version: str
    language: str
    phone_inventory: str = "en-US-arpabet39-v1"
    lexicon: str | None = None
    budget: Budget
    execution: ExecutionSpec = ExecutionSpec()
    voices: list[VoiceRef] = Field(min_length=1)
    targets: list[Target] = Field(min_length=1)
    variation: Variation = Variation()
    augmentations: list[AugmentationSpec] = Field(default_factory=list)
    manifest_sha256: str = ""

    def target(self, target_id: str) -> Target:
        return next(t for t in self.targets if t.target_id == target_id)


def _refuse(code: str, message: str, found: Any, required: str) -> ConfigError:
    return ConfigError(code, message, field="manifest", found=found, required=required)


def manifest_from_dict(
    raw: Mapping[str, Any],
    *,
    voices: Mapping[str, VoiceProfile] | None = None,
    require_approved: bool = True,
) -> GenerationManifest:
    """Validate a manifest mapping; ``manifest_sha256`` is the hash of its canonical JSON."""
    data = dict(raw)
    data.pop("manifest_sha256", None)
    digest = sha256_bytes(canonical_json(data))
    try:
        manifest = GenerationManifest.model_validate({**data, "manifest_sha256": digest})
    except ValidationError as exc:
        first = exc.errors()[0]
        raise _refuse(
            "E-MANIFEST-INVALID",
            f"manifest invalid: {first['msg']}",
            ".".join(str(p) for p in first["loc"]),
            "contracts/corpus-manifest.md",
        ) from exc
    inventory = load_inventory(manifest.phone_inventory)
    for target in manifest.targets:
        try:
            inventory.validate_symbols(target.expected_phones or [], where=target.target_id)
        except CorpusRefused as exc:
            raise _refuse(
                "E-MANIFEST-PHONE",
                exc.message,
                f"{target.target_id}: {exc.found}",
                f"symbols of {inventory.inventory_id}",
            ) from exc
    registry = voices if voices is not None else load_voices()
    for ref in manifest.voices:
        profile = registry.get(ref.voice_id)
        if profile is None:
            raise _refuse(
                "E-MANIFEST-VOICE", "unknown voice", ref.voice_id, "a voice in configs/voices"
            )
        if require_approved and not profile.approved:
            raise _refuse(
                "E-MANIFEST-VOICE",
                "voice rights are not approved",
                f"{ref.voice_id} ({profile.rights_status})",
                "rights_status = approved",
            )
    return manifest


def load_manifest(
    path: Path | str,
    *,
    voices: Mapping[str, VoiceProfile] | None = None,
    require_approved: bool = True,
) -> GenerationManifest:
    source = Path(path)
    try:
        text = source.read_text(encoding="utf-8")
        raw = json.loads(text) if source.suffix == ".json" else tomllib.loads(text)
    except (OSError, ValueError) as exc:
        raise _refuse(
            "E-MANIFEST-INVALID", f"cannot read manifest: {exc}", source.name, "TOML or JSON"
        ) from exc
    return manifest_from_dict(raw, voices=voices, require_approved=require_approved)
