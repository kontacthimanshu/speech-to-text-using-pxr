"""Frozen manifests: immutable, hashed role lists (FR-022, data-model §15)."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, ConfigDict

from pare.corpus.registry import CorpusStore
from pare.corpus.splits import CorpusSplit, now_utc
from pare.errors import CorpusRefused
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes


class FrozenManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    split_id: str
    policy: dict[str, Any]
    policy_sha256: str
    roles: dict[str, list[dict[str, str]]]
    excluded: list[dict[str, str]]
    frozen_sha256: str

    def body(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude={"frozen_sha256"})


def _digest(body: dict[str, Any]) -> str:
    return sha256_bytes(canonical_json(body))


def freeze(split: CorpusSplit) -> FrozenManifest:
    if split.status == "compromised":
        raise CorpusRefused(
            "E-SPLIT-FROZEN",
            "compromised splits cannot be frozen again",
            field="split_id",
            found=split.split_id,
            required="a new split id",
        )
    body = {
        "split_id": split.split_id,
        "policy": split.policy,
        "policy_sha256": split.policy_sha256,
        "roles": split.roles,
        "excluded": split.excluded,
    }
    return FrozenManifest(**body, frozen_sha256=_digest(body))


def store_frozen(frozen: FrozenManifest, store: CorpusStore) -> None:
    """Write the frozen manifest once; the split moves ``draft -> frozen``."""
    split = store.get_split(frozen.split_id)
    if split.status != "draft" or store.frozen_path(frozen.split_id).exists():
        raise CorpusRefused(
            "E-SPLIT-FROZEN",
            "split is already frozen; it cannot be modified",
            field="split_id",
            found=frozen.split_id,
            required="a draft split",
        )
    store.files.put(
        f"corpus/frozen/{frozen.split_id}.json", canonical_json(frozen.model_dump(mode="json"))
    )
    split.status = "frozen"
    split.history.append({"status": "frozen", "at_utc": now_utc(), "reason": frozen.frozen_sha256})
    store.put_split(split)


def load_frozen(split_id: str, store: CorpusStore) -> FrozenManifest:
    path = store.frozen_path(split_id)
    if not path.is_file():
        raise CorpusRefused(
            "E-CORPUS-STATE",
            "split has no frozen manifest",
            field="split_id",
            found=split_id,
            required="a frozen split",
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    claimed = data.pop("frozen_sha256", None)
    if claimed != _digest(data):
        raise CorpusRefused(
            "E-SPLIT-HASH",
            "frozen manifest does not match its hash",
            field="frozen_sha256",
            found=_digest(data),
            required=claimed,
        )
    return FrozenManifest(**data, frozen_sha256=claimed)


def mark_compromised(split_id: str, store: CorpusStore, reason: str) -> CorpusSplit:
    """Terminal state; the frozen manifest and its results are retained."""
    split: CorpusSplit = store.get_split(split_id)
    if split.status != "frozen":
        raise CorpusRefused(
            "E-SPLIT-FROZEN",
            f"only frozen splits can be compromised (status {split.status})",
            field="split_id",
            found=split_id,
            required="status frozen",
        )
    split.status = "compromised"
    split.history.append({"status": "compromised", "at_utc": now_utc(), "reason": reason})
    store.put_split(split)
    return split
