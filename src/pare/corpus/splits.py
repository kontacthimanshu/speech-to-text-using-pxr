"""Group-hash split assignment (FR-021, research R-012).

Roles are assigned per component, never per sample: samples are joined by identity group (unless
speaker overlap is intentionally allowed), augmentation family, duplicate family and recording, and
each component takes ``SHA-256(salt || key) mod 1000`` against the role proportions. Sentence
samples must also keep their text held out: a sentence whose text is assigned to a different role
than its speaker group is excluded from the split (listed with reason ``text_held_out``).
"""

from __future__ import annotations

import hashlib
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pare.corpus._unionfind import UnionFind
from pare.corpus.records import CorpusSample
from pare.corpus.registry import CorpusStore
from pare.errors import ConfigError, CorpusRefused
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes

ROLES = ("reference", "validation", "test")


class Proportions(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    reference: float = Field(ge=0)
    validation: float = Field(ge=0)
    test: float = Field(ge=0)

    @model_validator(mode="after")
    def _sums_to_one(self) -> Proportions:
        if abs(self.reference + self.validation + self.test - 1.0) > 1e-9:
            raise ValueError("proportions must sum to 1")
        return self


class Overlap(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    speaker: bool = False


class SplitPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    policy_id: str
    group_key: Literal["source_identity"] = "source_identity"
    salt: str = Field(min_length=1)
    proportions: Proportions
    intentional_overlap: Overlap = Overlap()

    @property
    def sha256(self) -> str:
        return sha256_bytes(canonical_json(self.model_dump(mode="json")))


class CorpusSplit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    split_id: str
    policy: dict[str, Any]
    policy_sha256: str
    roles: dict[str, list[dict[str, str]]]
    excluded: list[dict[str, str]] = Field(default_factory=list)
    status: Literal["draft", "frozen", "compromised"] = "draft"
    history: list[dict[str, str]] = Field(default_factory=list)

    @property
    def intentional_speaker_overlap(self) -> bool:
        return bool(self.policy.get("intentional_overlap", {}).get("speaker", False))


def load_split_policy(path: Path | str) -> SplitPolicy:
    try:
        return SplitPolicy.model_validate(tomllib.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:
        raise ConfigError(
            "E-CONFIG-INVALID",
            f"invalid split policy: {exc}",
            field="policy",
            found=str(path),
            required="configs/splits/*.toml",
        ) from exc


def role_for(key: str, policy: SplitPolicy) -> str:
    bucket = int(hashlib.sha256(policy.salt.encode() + key.encode()).hexdigest(), 16) % 1000
    p = policy.proportions
    if bucket < round(p.reference * 1000):
        return "reference"
    if bucket < round((p.reference + p.validation) * 1000):
        return "validation"
    return "test"


def group_key(sample: CorpusSample) -> str:
    source = "human" if sample.provider == "human" else "synthetic"
    return f"{source}|{sample.identity_group}"


def now_utc() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def assign_splits(
    store: CorpusStore, policy: SplitPolicy, split_id: str | None = None
) -> CorpusSplit:
    sid = split_id or policy.policy_id
    if store.split_exists(sid):
        existing = store.get_split(sid)
        if existing.status != "draft":
            raise CorpusRefused(
                "E-SPLIT-FROZEN",
                f"split is {existing.status}; use a new split id",
                field="split_id",
                found=sid,
                required="a draft or new split id",
            )
    samples = {s.sample_id: s for s in store.samples() if s.accepted}
    uf = UnionFind(samples)
    first_by: dict[str, str] = {}

    def join(kind: str, value: str | None, sample_id: str) -> None:
        if value:
            anchor = first_by.setdefault(f"{kind}:{value}", sample_id)
            uf.union(anchor, sample_id)

    for s in samples.values():
        if not policy.intentional_overlap.speaker:
            join("group", group_key(s), s.sample_id)
        join("family", s.augmentation_lineage.family_id, s.sample_id)
        join("dup", s.duplicate_family_id, s.sample_id)
        join("rec", s.recording_id, s.sample_id)
    roles: dict[str, list[dict[str, str]]] = {r: [] for r in ROLES}
    excluded: list[dict[str, str]] = []
    for members in uf.groups().values():
        keys = sorted(
            group_key(samples[m])
            if not policy.intentional_overlap.speaker
            else samples[m].augmentation_lineage.family_id
            for m in members
        )
        role = role_for(keys[0], policy)
        for m in members:
            s = samples[m]
            if (
                s.target_kind == "sentence"
                and role_for(f"text|{s.normalized_text}", policy) != role
            ):
                excluded.append({"sample_id": m, "reason": "text_held_out"})
                continue
            roles[role].append({"sample_id": m, "content_sha256": s.checksums["wav"]})
            if s.split != role:
                store.put_sample(s.model_copy(update={"split": role}))
    for entries in roles.values():
        entries.sort(key=lambda e: e["sample_id"])
    excluded.sort(key=lambda e: e["sample_id"])
    split = CorpusSplit(
        split_id=sid,
        policy=policy.model_dump(mode="json"),
        policy_sha256=policy.sha256,
        roles=roles,
        excluded=excluded,
        history=[{"status": "draft", "at_utc": now_utc(), "reason": "assigned"}],
    )
    store.put_split(split)
    return split
