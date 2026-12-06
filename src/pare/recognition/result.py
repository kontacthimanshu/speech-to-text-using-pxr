"""``pare-recognition-result/1`` (contracts/recognition-result.md, data-model §6)."""

from __future__ import annotations

import json
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA: Final = "pare-recognition-result/1"
SCORE_SEMANTICS: Final = "distance: lower is closer; not a probability"
Outcome = Literal["recognised", "uncertain", "rejected"]
Reason = Literal[
    "no_speech", "duration_out_of_range", "out_of_vocabulary_or_low_similarity", "low_margin"
]

_STRICT = ConfigDict(extra="forbid", frozen=True)


class InputInfo(BaseModel):
    model_config = _STRICT
    kind: Literal["wav", "m4a", "pxr"]
    sha256: str
    pxr_sha256: str | None
    sidecar: bool
    duration_s: float | None
    converted_with: str | None
    #: Codec and decoder of a compressed input (``.m4a``); ``None`` for WAV and PXR.
    decoder: str | None = None


class Candidate(BaseModel):
    model_config = _STRICT
    rank: int = Field(ge=1)
    word: str
    distance_raw: float
    distance_norm: float
    best_template_id: str


class Alignment(BaseModel):
    model_config = _STRICT
    pairs: list[tuple[int, int]]
    query_frames: tuple[int, int]
    template_frames: tuple[int, int]
    seconds: list[tuple[float, float]] | None


class Versions(BaseModel):
    model_config = _STRICT
    pare: str
    dictionary_id: str
    dictionary_format_version: int
    dictionary_sha256: str
    matcher_id: str
    frontend_id: str
    rejection_rule_id: str | None
    feature_config_id: str


class RecognitionResult(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, populate_by_name=True, serialize_by_alias=True
    )

    schema_id: Literal["pare-recognition-result/1"] = Field(default=SCHEMA, alias="schema")
    input: InputInfo
    outcome: Outcome
    word: str | None
    reason: Reason | None
    margin: float | None
    candidates: list[Candidate]
    alignment: Alignment | None
    versions: Versions
    quality_flags: list[str]
    score_semantics: Literal["distance: lower is closer; not a probability"] = SCORE_SEMANTICS

    def to_json(self) -> bytes:
        """Compact canonical JSON (sorted keys, ``(",", ":")``, LF): byte-identical on repeat."""
        text = json.dumps(
            self.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        return (text + "\n").encode("utf-8")
