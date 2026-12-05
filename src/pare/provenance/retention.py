"""Retention of originals and audited deletion (Principle I, FR-007, research R-019).

Originals are stored content-addressed under the data root: ``recordings/<sha>.wav`` and
``pcm/<sha>.pcm16``. Under ``delete_after_features`` they are deleted only after a verified
conversion; each deletion appends a RetentionEvent to ``retention-log.jsonl`` and the hash joins
the deleted-content registry, so deleted personal data is never silently regenerated.
"""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from pare.errors import RetentionRefused
from pare.provenance.store import ContentStore

if TYPE_CHECKING:
    from pare.audio import NormalizedAudio, RawAudio

LOG = "retention-log.jsonl"
REGISTRY = "deleted-registry.txt"
_LOCK = threading.Lock()


class RetentionPolicy(StrEnum):
    RETAIN = "retain"
    DELETE_AFTER_FEATURES = "delete_after_features"


@dataclass(frozen=True)
class StoredOriginals:
    wav_path: str
    pcm_path: str
    wav_sha256: str
    pcm16_sha256: str


@dataclass(frozen=True)
class RetentionEvent:
    artifact_kind: str
    sha256: str
    policy: str
    at_utc: str
    reason: str


def _hex(sha: str) -> str:
    return sha.removeprefix("sha256:")


def wav_rel(sha: str) -> str:
    return f"recordings/{_hex(sha)}.wav"


def pcm_rel(sha: str) -> str:
    return f"pcm/{_hex(sha)}.pcm16"


def deleted_hashes(store: ContentStore) -> set[str]:
    if not store.exists(REGISTRY):
        return set()
    return {line.strip() for line in store.read(REGISTRY).decode("utf-8").splitlines() if line}


def is_deleted(sha256: str, store: ContentStore) -> bool:
    return sha256 in deleted_hashes(store)


def refuse_if_deleted(sha256: str, store: ContentStore, *, what: str = "recording") -> None:
    if is_deleted(sha256, store):
        raise RetentionRefused(
            "E-RETENTION-DELETED",
            f"this {what} was deleted under retention policy and may not be regenerated",
            field="sha256",
            found=sha256,
            required="content not in the deleted-content registry",
        )


def _put_once(store: ContentStore, rel: str, data: bytes) -> None:
    if store.exists(rel) and store.read(rel) == data:
        return
    store.put(rel, data, force=True)


def store_originals(
    recording: RawAudio, normalized: NormalizedAudio, store: ContentStore
) -> StoredOriginals:
    """Store the original WAV bytes and canonical PCM16 (idempotent for identical content)."""
    refuse_if_deleted(recording.wav_sha256, store)
    refuse_if_deleted(normalized.pcm16_sha256, store, what="normalised PCM")
    _put_once(store, wav_rel(recording.wav_sha256), recording.wav_bytes)
    _put_once(store, pcm_rel(normalized.pcm16_sha256), normalized.pcm16)
    return StoredOriginals(
        wav_rel(recording.wav_sha256),
        pcm_rel(normalized.pcm16_sha256),
        recording.wav_sha256,
        normalized.pcm16_sha256,
    )


def apply_retention(record: Any, store: ContentStore) -> list[RetentionEvent]:
    """Apply the record's policy after a verified conversion; never deletes on failure."""
    if record.status != "succeeded":
        return []
    if RetentionPolicy(record.retention_policy) is RetentionPolicy.RETAIN:
        record.retention = RetentionPolicy.RETAIN.value
        return []
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    events = []
    with _LOCK:
        for kind, sha, rel in (
            ("wav", record.wav_sha256, wav_rel(record.wav_sha256)),
            ("pcm16", record.pcm16_sha256, pcm_rel(record.pcm16_sha256)),
        ):
            if store.exists(rel):
                store.delete(rel)
            events.append(
                RetentionEvent(
                    kind,
                    sha,
                    RetentionPolicy.DELETE_AFTER_FEATURES.value,
                    now,
                    "verified conversion completed",
                )
            )
        log = store.read(LOG) if store.exists(LOG) else b""
        log += b"".join(json.dumps(asdict(e), sort_keys=True).encode() + b"\n" for e in events)
        store.put(LOG, log, force=True)
        known = deleted_hashes(store) | {e.sha256 for e in events}
        store.put(REGISTRY, "".join(f"{h}\n" for h in sorted(known)).encode(), force=True)
    record.retention = "deleted"
    return events
