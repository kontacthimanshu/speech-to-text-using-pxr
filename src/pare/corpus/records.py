"""Corpus sample records with every FR-017 field (data-model §11, corpus-manifest contract §2)."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from pare.errors import CorpusRefused
from pare.provenance.canonical_json import canonical_json

_STRICT = ConfigDict(extra="forbid", frozen=True)
_DISPOSITION = re.compile(r"^(accepted|invalid|quarantined:[a-z_]+)$")
TimingProvenance = Literal["provider_estimate", "automatic_alignment", "human_verified"]


class _Record(BaseModel):
    model_config = _STRICT

    @classmethod
    def model_validate(cls, obj: Any, **kwargs: Any) -> Self:
        try:
            return super().model_validate(obj, **kwargs)
        except ValidationError as exc:
            first = exc.errors()[0]
            raise CorpusRefused(
                "E-CORPUS-RECORD",
                f"{cls.__name__} invalid: {first['msg']}",
                field=".".join(str(p) for p in first["loc"]),
                found=str(first.get("input"))[:80],
                required="data-model §11",
            ) from exc


class Timing(_Record):
    unit: str
    start_s: float = Field(ge=0)
    end_s: float = Field(ge=0)
    provenance: TimingProvenance


class AugmentationOp(_Record):
    op: str
    params: dict[str, float]
    seed: int | None = None


class AugmentationLineage(_Record):
    parent_sample_id: str | None = None
    family_id: str
    ops: list[AugmentationOp] = Field(default_factory=list)


class Annotation(_Record):
    annotation_id: str
    sample_id: str
    spans: list[dict[str, Any]]
    provenance_class: str
    reviewer: str
    audit_status: Literal["unaudited", "passed", "failed"]
    uncertainty: float | None = None


_REQUIRED_WHEN_ACCEPTED = (
    "recording_id",
    "provider_model",
    "provider_version",
    "rights_ref",
    "voice_id",
    "identity_group",
    "language",
    "accent",
)


class CorpusSample(_Record):
    schema_version: Literal[1] = 1
    sample_id: str = Field(min_length=1)
    recording_id: str | None
    intended_text: str
    normalized_text: str
    expected_phones: list[str] | None = None
    pronunciation_variants: list[list[str]] = Field(default_factory=list)
    voice_id: str | None
    identity_group: str | None
    provider: str
    provider_model: str | None
    provider_version: str | None
    synthesis_settings: dict[str, Any] = Field(default_factory=dict)
    seed: int | None = None
    source_type: Literal["synthetic", "human", "augmented"]
    language: str | None
    accent: str | None
    augmentation_lineage: AugmentationLineage
    audio_params: dict[str, Any]
    checksums: dict[str, str]
    rights_ref: str | None
    split: Literal["reference", "validation", "test", "unassigned"] = "unassigned"
    duplicate_family_id: str | None = None
    quality_disposition: str = "accepted"
    timings: list[Timing] = Field(default_factory=list)
    target_id: str | None = None
    target_kind: str | None = None
    context_type: str | None = None
    #: Set by spare-cell selection after dedupe (data-model §2); only ``kept`` enters a
    #: ``grid_roles`` split. ``None`` for samples outside a role grid.
    selection_status: Literal["kept", "spare_unused", "duplicate"] | None = None

    @field_validator("quality_disposition")
    @classmethod
    def _disposition(cls, value: str) -> str:
        if not _DISPOSITION.match(value):
            raise ValueError(
                "quality_disposition must be accepted | invalid | quarantined:<reason>"
            )
        return value

    @model_validator(mode="after")
    def _complete_when_accepted(self) -> CorpusSample:
        if self.quality_disposition != "accepted":
            return self
        missing = [name for name in _REQUIRED_WHEN_ACCEPTED if getattr(self, name) in (None, "")]
        if not {"wav", "pcm16"} <= set(self.checksums):
            missing.append("checksums")
        if missing:
            raise CorpusRefused(
                "E-CORPUS-RECORD",
                "accepted sample lacks FR-017 fields",
                field=",".join(missing),
                found=self.sample_id,
                required="all FR-017 fields for accepted samples",
            )
        return self

    @property
    def accepted(self) -> bool:
        return self.quality_disposition == "accepted"

    @property
    def family_key(self) -> str:
        """Independent-realisation key: duplicate family, else the sample itself."""
        return self.duplicate_family_id or self.sample_id


def sample_bytes(sample: CorpusSample) -> bytes:
    data = sample.model_dump(mode="json")
    if data.get("selection_status") is None:
        data.pop("selection_status", None)  # Phase 1 records stay byte-identical
    return canonical_json(data)


def check_timings(sample: CorpusSample, annotations: Iterable[Annotation]) -> None:
    """``human_verified`` timings require a passed independent audit (data-model §11)."""
    if not any(t.provenance == "human_verified" for t in sample.timings):
        return
    passed = any(
        a.sample_id == sample.sample_id and a.audit_status == "passed" for a in annotations
    )
    if not passed:
        raise CorpusRefused(
            "E-CORPUS-TIMING-UNVERIFIED",
            "human_verified timings need an Annotation with audit_status=passed",
            field="timings",
            found=sample.sample_id,
            required="passed audit",
        )


def with_provider_alignment(
    sample: CorpusSample, spans: Iterable[tuple[str, float, float]]
) -> CorpusSample:
    """Attach provider alignments as estimates; intended labels are never changed (scenario 6)."""
    timings = [
        *sample.timings,
        *(Timing(unit=u, start_s=s, end_s=e, provenance="provider_estimate") for u, s, e in spans),
    ]
    return sample.model_copy(update={"timings": timings})
