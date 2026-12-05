"""Import external audio with rights records (FR-019, FR-020, research R-009).

Layouts: Speech Commands (``<word>/<speaker>_nohash_<n>.wav``) or any directory with a
``labels.jsonl`` (``{"path", "text", "speaker", "accent"?}`` per line). Logs carry counts only -
never transcripts, labelled paths or speaker identifiers.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pare.config.limits import Limits
from pare.corpus.quality import assess_wav
from pare.corpus.records import AugmentationLineage, CorpusSample
from pare.corpus.registry import CorpusStore
from pare.corpus.rights import RightsRecord
from pare.corpus.textnorm import normalize_text
from pare.errors import AudioRefused, ConfigError
from pare.provenance.hashing import sha256_bytes

LOG = logging.getLogger(__name__)


@dataclass
class ImportReport:
    imported: int = 0
    unchanged: int = 0
    sample_ids: list[str] = field(default_factory=list)
    refused: list[dict[str, Any]] = field(default_factory=list)
    excluded: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "imported": self.imported,
            "unchanged": self.unchanged,
            "refused": self.refused,
            "excluded": self.excluded,
        }


def _entries(source: Path) -> list[tuple[Path, str, str, str | None, str]]:
    """(file, text, speaker, accent, layout) in deterministic order."""
    labels = source / "labels.jsonl"
    if labels.is_file():
        out = []
        for line in labels.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                speaker = sha256_bytes(str(row["speaker"]).encode()).removeprefix("sha256:")[:16]
                out.append(
                    (source / row["path"], row["text"], speaker, row.get("accent"), "labels")
                )
        return out
    entries: list[tuple[Path, str, str, str | None, str]] = []
    for wav in sorted(source.glob("*/*.wav")):
        if wav.parent.name.startswith("_"):
            continue  # background-noise folders carry no word label
        entries.append(
            (wav, wav.parent.name, wav.stem.split("_nohash_")[0], None, "speech_commands")
        )
    return entries


def import_samples(
    source: Path | str,
    rights: RightsRecord | None,
    store: CorpusStore,
    *,
    kind: str = "human",
    language: str = "en-US",
    accent: str | None = None,
    limits: Limits | None = None,
) -> ImportReport:
    """Register external clips. Without a rights record they are kept as ``invalid`` (never
    evidence); with an unapproved record they are kept but excluded from formal evidence."""
    root = Path(source)
    if not root.is_dir():
        raise ConfigError(
            "E-ARGS",
            "import source is not a directory",
            field="source",
            found=root.name,
            required="an existing directory of WAV files",
        )
    report = ImportReport()
    if rights is not None:
        store.put_rights(rights)
    for path, text, speaker, row_accent, layout in _entries(root):
        rel = path.relative_to(root).as_posix()
        data = path.read_bytes()
        sha = sha256_bytes(data)
        if store.is_deleted(sha):
            report.refused.append({"path": rel, "code": "E-RETENTION-DELETED"})
            continue
        try:
            described = store.describe_audio(data, limits)
        except AudioRefused as exc:
            report.refused.append({"path": rel, "code": exc.code})
            continue
        quality = assess_wav(data, limits)
        group = f"sc-{speaker}" if layout == "speech_commands" else f"spk-{speaker}"
        sample_id = "smp_" + sha.removeprefix("sha256:")[:26]
        sample = CorpusSample.model_validate(
            {
                "sample_id": sample_id,
                "intended_text": text,
                "normalized_text": normalize_text(text),
                "expected_phones": None,
                "pronunciation_variants": [],
                "voice_id": f"{kind}:{group}",
                "identity_group": group,
                "provider": "human" if kind == "human" else "external",
                "provider_model": rights.rights_id if rights else "unknown",
                "provider_version": "n/a",
                "synthesis_settings": {
                    "original_filename": rel,
                    "speaker_hash": speaker,
                    "import_layout": layout,
                },
                "seed": None,
                "source_type": "human" if kind == "human" else "synthetic",
                "language": language,
                "accent": row_accent or accent or language,
                "augmentation_lineage": AugmentationLineage(
                    parent_sample_id=None, family_id=f"fam_{sample_id[4:]}"
                ),
                "rights_ref": rights.rights_id if rights else None,
                "quality_disposition": quality.disposition if rights else "invalid",
                "target_kind": "word",
                "context_type": "bare",
                **described,
            }
        )
        if store.has_sample(sample_id) and store.get_sample(sample_id) == sample:
            report.unchanged += 1
            continue
        store.put_audio(data)
        store.put_sample(sample)
        report.imported += 1
        report.sample_ids.append(sample_id)
    LOG.info(
        "import finished: %d imported, %d unchanged, %d refused",
        report.imported,
        report.unchanged,
        len(report.refused),
    )
    return report


def evidence_eligible(sample: CorpusSample, store: CorpusStore) -> bool:
    """Accepted, rights approved, not a test-double provider (SC-072)."""
    if not sample.accepted or sample.provider == "fake":
        return False
    rights = store.get_rights(sample.rights_ref)
    return rights is not None and rights.approved
