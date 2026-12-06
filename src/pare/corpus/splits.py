"""Split assignment: group hash (FR-021, research R-012) or declared grid roles (R2-005).

Roles are assigned per component, never per sample: samples are joined by identity group (unless
speaker overlap is intentionally allowed), augmentation family, duplicate family and recording, and
each component takes ``SHA-256(salt || key) mod 1000`` against the role proportions. Sentence
samples must also keep their text held out: a sentence whose text is assigned to a different role
than its speaker group is excluded from the split (listed with reason ``text_held_out``).

The ``grid_roles`` policy (Phase 2) takes the role from ``synthesis_settings.grid_role``: synthetic
samples must have been ``kept`` by spare-cell selection, human cohort takes and imported non-speech
segments carry the role assigned at import, and augmented samples inherit their parent's role.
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
    kind: Literal["group_hash", "grid_roles"] = "group_hash"
    group_key: Literal["source_identity"] = "source_identity"
    salt: str = Field(min_length=1)
    proportions: Proportions | None = None
    intentional_overlap: Overlap = Overlap()
    #: The enrolled-speaker experiment's intentional overlap; only ``grid_roles`` may set it.
    same_speaker_allowed: bool = False

    @model_validator(mode="after")
    def _kind_rules(self) -> SplitPolicy:
        if self.kind == "group_hash" and self.proportions is None:
            raise ValueError("a group_hash policy needs proportions")
        if self.same_speaker_allowed and self.kind != "grid_roles":
            raise ValueError("same_speaker_allowed is only valid for the grid_roles policy")
        return self

    @property
    def speaker_overlap(self) -> bool:
        return self.intentional_overlap.speaker or self.same_speaker_allowed

    def policy_dict(self) -> dict[str, Any]:
        """Canonical form; Phase 1 policies keep their exact earlier form and hash."""
        data = self.model_dump(mode="json")
        if self.kind == "group_hash":
            data.pop("kind")
            data.pop("same_speaker_allowed")
        elif data["proportions"] is None:
            data.pop("proportions")
        return data

    @property
    def sha256(self) -> str:
        return sha256_bytes(canonical_json(self.policy_dict()))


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
        return bool(
            self.policy.get("intentional_overlap", {}).get("speaker", False)
            or self.policy.get("same_speaker_allowed", False)
        )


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
    if p is None:
        raise RuntimeError("role_for needs a group_hash policy")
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
    _refuse_if_not_draft(store, sid)
    if policy.kind == "grid_roles":
        return _assign_grid_roles(store, policy, sid)
    samples = {s.sample_id: s for s in store.samples() if s.accepted}
    uf = UnionFind(samples)
    first_by: dict[str, str] = {}

    def join(kind: str, value: str | None, sample_id: str) -> None:
        if value:
            anchor = first_by.setdefault(f"{kind}:{value}", sample_id)
            uf.union(anchor, sample_id)

    for s in samples.values():
        if not policy.speaker_overlap:
            join("group", group_key(s), s.sample_id)
        join("family", s.augmentation_lineage.family_id, s.sample_id)
        join("dup", s.duplicate_family_id, s.sample_id)
        join("rec", s.recording_id, s.sample_id)
    roles: dict[str, list[dict[str, str]]] = {r: [] for r in ROLES}
    excluded: list[dict[str, str]] = []
    for members in uf.groups().values():
        keys = sorted(
            group_key(samples[m])
            if not policy.speaker_overlap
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
        policy=policy.policy_dict(),
        policy_sha256=policy.sha256,
        roles=roles,
        excluded=excluded,
        history=[{"status": "draft", "at_utc": now_utc(), "reason": "assigned"}],
    )
    store.put_split(split)
    return split


def _refuse_if_not_draft(store: CorpusStore, sid: str) -> None:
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


def _grid_role(sample: CorpusSample) -> tuple[str | None, str | None]:
    """``(role, None)`` or ``(None, exclusion reason)`` for a non-augmented sample."""
    role = sample.synthesis_settings.get("grid_role")
    if role not in ROLES:
        return None, "no_grid_role"
    if sample.source_type == "synthetic":
        if sample.selection_status is None:
            return None, "not_selected"
        if sample.selection_status != "kept":
            return None, sample.selection_status
    return str(role), None


def _assign_grid_roles(store: CorpusStore, policy: SplitPolicy, sid: str) -> CorpusSplit:
    samples = {s.sample_id: s for s in store.samples() if s.accepted}
    assigned: dict[str, str] = {}
    excluded: list[dict[str, str]] = []
    for s in samples.values():
        if s.source_type == "augmented":
            continue
        role, reason = _grid_role(s)
        if role is None:
            excluded.append({"sample_id": s.sample_id, "reason": str(reason)})
        else:
            assigned[s.sample_id] = role
    for s in samples.values():
        if s.source_type != "augmented":
            continue
        parent = s.augmentation_lineage.parent_sample_id
        if parent in assigned:
            assigned[s.sample_id] = assigned[parent]
        else:
            excluded.append({"sample_id": s.sample_id, "reason": "parent_not_in_split"})
    roles: dict[str, list[dict[str, str]]] = {r: [] for r in ROLES}
    for sample_id, role in assigned.items():
        s = samples[sample_id]
        roles[role].append({"sample_id": sample_id, "content_sha256": s.checksums["wav"]})
        if s.split != role:
            store.put_sample(s.model_copy(update={"split": role}))
    for entries in roles.values():
        entries.sort(key=lambda e: e["sample_id"])
    excluded.sort(key=lambda e: e["sample_id"])
    split = CorpusSplit(
        split_id=sid,
        policy=policy.policy_dict(),
        policy_sha256=policy.sha256,
        roles=roles,
        excluded=excluded,
        history=[{"status": "draft", "at_utc": now_utc(), "reason": "assigned"}],
    )
    store.put_split(split)
    return split
