"""Phonetic and human-vocabulary coverage (FR-014, FR-019, research R-020).

Labels are the *intended* phones (``label_basis``); actual phones are not verified in Phase 1.
Counts are independent accepted samples: one per duplicate family.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from pare.corpus.manifest import GenerationManifest
from pare.corpus.phonetics import PHONE_CLASSES, PhonemeInventory
from pare.corpus.registry import CorpusStore


@dataclass
class VocabularyCoverage:
    item: str
    speakers: int
    clips: int
    accents: dict[str, int]
    covered: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "item": self.item,
            "speakers": self.speakers,
            "clips": self.clips,
            "accents": self.accents,
            "covered": self.covered,
        }


@dataclass
class CoverageReport:
    matrix: dict[str, dict[str, dict[str, int]]]
    gaps: list[str]
    unsupported_contexts: list[dict[str, str]]
    human_vocabulary: list[VocabularyCoverage] = field(default_factory=list)
    label_basis: str = "intended_phones"

    def to_dict(self) -> dict[str, Any]:
        return {
            "phonetic": self.matrix,
            "gaps": self.gaps,
            "unsupported_contexts": self.unsupported_contexts,
            "human_vocabulary": [v.to_dict() for v in self.human_vocabulary],
            "label_basis": self.label_basis,
        }


def phonetic_coverage(
    store: CorpusStore,
    inventory: PhonemeInventory,
    manifest: GenerationManifest | None = None,
    *,
    source_type: str = "all",
) -> CoverageReport:
    keys: dict[tuple[str, str, str], set[str]] = {}
    for s in store.samples():
        if not s.accepted or not s.expected_phones:
            continue
        if source_type != "all" and s.source_type != source_type:
            continue
        for phone in set(s.expected_phones):
            if phone in inventory.symbols:
                keys.setdefault((phone, s.context_type or "bare", s.source_type), set()).add(
                    s.family_key
                )
    matrix: dict[str, dict[str, dict[str, int]]] = {}
    for (phone, ctx, src), families in sorted(keys.items()):
        matrix.setdefault(phone, {}).setdefault(ctx, {})[src] = len(families)
    covered = {inventory.by_symbol[p].phone_class for p in matrix}
    gaps = [c for c in PHONE_CLASSES if c not in covered]
    unsupported: list[dict[str, str]] = []
    if manifest is not None:
        unsupported += [
            {"target_id": t.target_id, "reason": "expect_unsupported"}
            for t in manifest.targets
            if t.expect_unsupported
        ]
        kinds = {t.target_id: t.kind for t in manifest.targets}
        from pare.corpus.runner import load_runs

        for run in load_runs(store):
            if run.manifest_sha256 != manifest.manifest_sha256:
                continue
            for item in run.items:
                if (
                    item.state == "failed_permanent"
                    and item.last_error == "E-PROVIDER-PERMANENT"
                    and kinds.get(item.target_id) == "phone_context"
                ):
                    unsupported.append(
                        {
                            "target_id": item.target_id,
                            "reason": f"provider could not render ({item.voice_id})",
                        }
                    )
    report = CoverageReport(matrix, gaps, unsupported)
    if manifest is not None:
        report.human_vocabulary = vocabulary_coverage(store, manifest, "human")
    return report


def vocabulary_coverage(
    store: CorpusStore, manifest: GenerationManifest, source_type: str = "human"
) -> list[VocabularyCoverage]:
    words: dict[str, str] = {}
    for t in manifest.targets:
        if t.kind == "word":
            words.setdefault(t.normalized_text, t.target_id)
    samples = [
        s
        for s in store.samples()
        if s.accepted and (source_type == "all" or s.source_type == source_type)
    ]
    out = []
    for item, target_id in words.items():
        hits = [s for s in samples if s.normalized_text == item or s.target_id == target_id]
        accents = Counter(s.accent or "unknown" for s in hits)
        out.append(
            VocabularyCoverage(
                item,
                len({s.identity_group for s in hits}),
                len(hits),
                dict(sorted(accents.items())),
                bool(hits),
            )
        )
    return out
