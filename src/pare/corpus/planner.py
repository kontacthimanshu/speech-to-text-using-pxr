"""Deterministic plan expansion (contracts/corpus-manifest.md §1, data-model §10)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from pare.corpus.manifest import GenerationManifest, GridCell, Target
from pare.corpus.providers.base import SynthesisRequest
from pare.corpus.voices import VoiceProfile, load_voices
from pare.errors import ConfigError
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes

NEUTRAL = {"rate": 1.0, "pitch": 0.0}


@dataclass(frozen=True)
class PlanItem:
    item_key: str
    target_id: str
    voice_id: str
    provider: str
    realization_index: int
    carrier: str
    unsupported: tuple[str, ...]
    request: SynthesisRequest
    request_sha256: str
    grid_role: str | None = None
    spare: bool = False
    required: int | None = None
    fixed_role: str | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "item_key": self.item_key,
            "target_id": self.target_id,
            "voice_id": self.voice_id,
            "provider": self.provider,
            "realization_index": self.realization_index,
            "carrier": self.carrier,
            "unsupported": list(self.unsupported),
            "request": self.request.to_dict(),
            "request_sha256": self.request_sha256,
        }
        if self.grid_role is not None:  # Phase 1 plans keep their hashes
            out.update(
                grid_role=self.grid_role,
                spare=self.spare,
                required=self.required,
                fixed_role=self.fixed_role,
            )
        return out


@dataclass(frozen=True)
class GenerationPlan:
    manifest: GenerationManifest
    items: list[PlanItem]
    skipped: list[dict[str, Any]]
    unsupported_contexts: list[dict[str, Any]]
    voices: Mapping[str, VoiceProfile] = field(repr=False)

    @property
    def manifest_sha256(self) -> str:
        return self.manifest.manifest_sha256

    def _body(self) -> dict[str, Any]:
        return {
            "manifest_id": self.manifest.manifest_id,
            "manifest_sha256": self.manifest_sha256,
            "items": [i.to_dict() for i in self.items],
            "skipped": self.skipped,
            "unsupported_contexts": self.unsupported_contexts,
        }

    @property
    def plan_sha256(self) -> str:
        return sha256_bytes(canonical_json(self._body()))

    def to_dict(self) -> dict[str, Any]:
        return {**self._body(), "plan_sha256": self.plan_sha256}

    def for_provider(self, provider: str) -> GenerationPlan:
        return replace(self, items=[i for i in self.items if i.provider == provider])


@dataclass(frozen=True)
class _Cell:
    carrier: str
    text: str
    rate: float
    pitch: float
    noise_scale: float | None
    seed_offset: int = 0
    role: str | None = None
    spare: bool = False
    required: int | None = None


def _grid_cells(target: Target, grid: list[GridCell], fixed_role: str | None) -> list[_Cell]:
    cells = [
        c
        for c in grid
        if c.applies_to(fixed_role)
        and (fixed_role is not None or target.role is None or c.role == target.role)
    ]
    required: dict[str, int] = {}
    for c in cells:
        if not c.spare:
            required[c.role] = required.get(c.role, 0) + 1
    return [
        _Cell(
            c.text_form,
            c.text_form.replace("{w}", target.text),
            c.rate,
            c.pitch_semitones,
            c.noise_scale,
            c.seed,
            c.role,
            c.spare,
            required.get(c.role, 0),
        )
        for c in cells
    ]


def _product_cells(target: Target, manifest: GenerationManifest) -> list[_Cell]:
    v = manifest.variation
    cells = [
        _Cell(c, c.replace("{w}", f.replace("{w}", target.text)), r, p, n)
        for c in target.carriers
        for f in v.text_forms
        for r in v.rate
        for p in v.pitch_semitones
        for n in v.noise_scale
    ]
    return cells[: v.realizations_per_target_voice]


def plan(
    manifest: GenerationManifest, voices: Mapping[str, VoiceProfile] | None = None
) -> GenerationPlan:
    """Targets x voices x cells. Without a grid the cells are carriers x text forms x rate x pitch
    x noise scale, truncated per target-voice to ``realizations_per_target_voice``; with a grid
    (R2-005) they are the declared cells that apply to the voice (a ``fixed_role`` voice only
    gets its own role). Unsupported controls are dropped and recorded, and settings that are no
    longer distinct are skipped as ``not_distinct``."""
    registry = voices if voices is not None else load_voices()
    grid = manifest.variation.grid
    items: list[PlanItem] = []
    skipped: list[dict[str, Any]] = []
    unsupported_contexts: list[dict[str, Any]] = []
    for ref in manifest.voices:
        profile = registry[ref.voice_id]
        if profile.fixed_role is not None and grid is None:
            raise ConfigError(
                "E-MANIFEST-INVALID",
                "a fixed-role (held-out) voice needs a role grid",
                field="variation.grid",
                found=ref.voice_id,
                required="variation.grid with cells for its role",
            )
    for target in manifest.targets:
        if target.expect_unsupported:
            unsupported_contexts.append(
                {
                    "target_id": target.target_id,
                    "reason": "expect_unsupported: declared unsupported or phonotactically "
                    "impossible context; reported, never generated as evidence",
                }
            )
            continue
        for ref in manifest.voices:
            profile = registry[ref.voice_id]
            caps = profile.capabilities
            cells = (
                _grid_cells(target, grid, profile.fixed_role)
                if grid is not None
                else _product_cells(target, manifest)
            )
            noise_ok = profile.provider in ("piper", "fake")
            seen: set[tuple[Any, ...]] = set()
            for index, cell in enumerate(cells):
                unsupported: list[str] = []
                if not caps.rate and cell.rate != NEUTRAL["rate"]:
                    unsupported.append("rate")
                if not caps.pitch and cell.pitch != NEUTRAL["pitch"]:
                    unsupported.append("pitch")
                if not noise_ok and cell.noise_scale is not None:
                    unsupported.append("noise_scale")
                eff_rate = cell.rate if caps.rate else NEUTRAL["rate"]
                eff_pitch = cell.pitch if caps.pitch else NEUTRAL["pitch"]
                eff_noise = cell.noise_scale if noise_ok else None
                seed = manifest.execution.seed + index + cell.seed_offset if caps.seed else None
                key = (
                    cell.text,
                    float(eff_rate),
                    float(eff_pitch),
                    eff_noise,
                    cell.seed_offset,
                    cell.role,
                )
                settings: dict[str, Any] = {"rate": cell.rate, "pitch_semitones": cell.pitch}
                if cell.noise_scale is not None:
                    settings["noise_scale"] = cell.noise_scale
                base = {
                    "target_id": target.target_id,
                    "voice_id": ref.voice_id,
                    "realization_index": index,
                    "carrier": cell.carrier,
                    "settings": settings,
                }
                if cell.role is not None:
                    base["grid_role"] = cell.role
                if key in seen:
                    skipped.append({**base, "reason": "not_distinct", "unsupported": unsupported})
                    continue
                seen.add(key)
                phonemes = (
                    tuple(target.expected_phones)
                    if target.text.startswith("[[")
                    and caps.phoneme_input
                    and target.expected_phones
                    else None
                )
                request = SynthesisRequest(
                    text=cell.text,
                    voice_id=ref.voice_id,
                    rate=float(eff_rate),
                    pitch_semitones=float(eff_pitch),
                    phonemes=phonemes,
                    seed=seed,
                    noise_scale=eff_noise,
                )
                request_sha = request.sha256
                body: dict[str, Any] = {
                    "target_id": target.target_id,
                    "voice_id": ref.voice_id,
                    "realization_index": index,
                    "request_sha256": request_sha,
                }
                if cell.role is not None:
                    body["grid_role"] = cell.role
                items.append(
                    PlanItem(
                        sha256_bytes(canonical_json(body)),
                        target.target_id,
                        ref.voice_id,
                        profile.provider,
                        index,
                        cell.carrier,
                        tuple(unsupported),
                        request,
                        request_sha,
                        grid_role=cell.role,
                        spare=cell.spare,
                        required=cell.required,
                        fixed_role=profile.fixed_role,
                    )
                )
    return GenerationPlan(manifest, items, skipped, unsupported_contexts, registry)
