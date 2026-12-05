"""Deterministic plan expansion (contracts/corpus-manifest.md §1, data-model §10)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from pare.corpus.manifest import GenerationManifest
from pare.corpus.providers.base import SynthesisRequest
from pare.corpus.voices import VoiceProfile, load_voices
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

    def to_dict(self) -> dict[str, Any]:
        return {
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


def plan(
    manifest: GenerationManifest, voices: Mapping[str, VoiceProfile] | None = None
) -> GenerationPlan:
    """targets x voices x carriers x variation grid x realization index, truncated per
    target-voice to ``realizations_per_target_voice``; unsupported controls are dropped and
    recorded, and settings that are no longer distinct are skipped as ``not_distinct``."""
    registry = voices if voices is not None else load_voices()
    variation = manifest.variation
    items: list[PlanItem] = []
    skipped: list[dict[str, Any]] = []
    unsupported_contexts: list[dict[str, Any]] = []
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
            combos = [
                (c, r, p)
                for c in target.carriers
                for r in variation.rate
                for p in variation.pitch_semitones
            ]
            seen: set[tuple[str, float, float]] = set()
            for index, (carrier, rate, pitch) in enumerate(
                combos[: variation.realizations_per_target_voice]
            ):
                unsupported: list[str] = []
                if not caps.rate and rate != NEUTRAL["rate"]:
                    unsupported.append("rate")
                if not caps.pitch and pitch != NEUTRAL["pitch"]:
                    unsupported.append("pitch")
                eff_rate = rate if caps.rate else NEUTRAL["rate"]
                eff_pitch = pitch if caps.pitch else NEUTRAL["pitch"]
                key = (carrier, float(eff_rate), float(eff_pitch))
                base = {
                    "target_id": target.target_id,
                    "voice_id": ref.voice_id,
                    "realization_index": index,
                    "carrier": carrier,
                    "settings": {"rate": rate, "pitch_semitones": pitch},
                }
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
                    text=carrier.replace("{w}", target.text),
                    voice_id=ref.voice_id,
                    rate=float(eff_rate),
                    pitch_semitones=float(eff_pitch),
                    phonemes=phonemes,
                    seed=manifest.execution.seed + index if caps.seed else None,
                )
                request_sha = request.sha256
                item_key = sha256_bytes(
                    canonical_json(
                        {
                            "target_id": target.target_id,
                            "voice_id": ref.voice_id,
                            "realization_index": index,
                            "request_sha256": request_sha,
                        }
                    )
                )
                items.append(
                    PlanItem(
                        item_key,
                        target.target_id,
                        ref.voice_id,
                        profile.provider,
                        index,
                        carrier,
                        tuple(unsupported),
                        request,
                        request_sha,
                    )
                )
    return GenerationPlan(manifest, items, skipped, unsupported_contexts, registry)
