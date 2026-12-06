"""Leakage audit of a frozen manifest (FR-023, research R-012)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pare.corpus.freeze import FrozenManifest
from pare.corpus.records import CorpusSample
from pare.corpus.registry import CorpusStore

CHECKS: dict[str, Callable[[CorpusSample], str | None]] = {
    "recording": lambda s: s.recording_id,
    "family": lambda s: s.augmentation_lineage.family_id,
    "speaker": lambda s: s.identity_group,
    "duplicate": lambda s: s.duplicate_family_id,
    "text_template": lambda s: s.normalized_text if s.target_kind == "sentence" else None,
}


@dataclass
class LeakageAudit:
    split_id: str
    frozen_sha256: str
    checks: dict[str, dict[str, Any]]
    passed: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "split_id": self.split_id,
            "frozen_sha256": self.frozen_sha256,
            "checks": self.checks,
            "passed": self.passed,
        }


def leakage_audit(frozen: FrozenManifest, store: CorpusStore) -> LeakageAudit:
    role_of = {e["sample_id"]: role for role, entries in frozen.roles.items() for e in entries}
    samples = {sid: store.get_sample(sid) for sid in role_of}
    speaker_allowed = bool(
        frozen.policy.get("intentional_overlap", {}).get("speaker", False)
        or frozen.policy.get("same_speaker_allowed", False)
    )
    checks: dict[str, dict[str, Any]] = {}
    for name, key in CHECKS.items():
        roles_by: dict[str, set[str]] = {}
        for sid, sample in samples.items():
            value = key(sample)
            if value:
                roles_by.setdefault(value, set()).add(role_of[sid])
        overlapping = sorted(v for v, roles in roles_by.items() if len(roles) > 1)
        allowed = name == "speaker" and speaker_allowed
        checks[name] = {
            "status": "pass" if not overlapping or allowed else "fail",
            "count": len(overlapping),
            "allowed": allowed,
            "examples": overlapping[:5] if name != "text_template" else [],
        }
    passed = all(c["status"] == "pass" for c in checks.values())
    return LeakageAudit(frozen.split_id, frozen.frozen_sha256, checks, passed)
