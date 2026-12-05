"""Self-contained, hash-listed export bundles (FR-018, research R-020)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from pare.corpus.importer import ImportReport
from pare.corpus.registry import ROOT, CorpusStore
from pare.errors import BundleRefused, ConfigError, CorpusRefused
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes
from pare.provenance.store import write_bytes_atomic

KINDS = {
    "samples": "sample",
    "audio": "audio",
    "rights": "rights",
    "voices": "voice",
    "manifests": "manifest",
    "splits": "split",
    "frozen": "frozen",
}


@dataclass
class ExportBundle:
    out: str
    files: list[dict[str, str]] = field(default_factory=list)
    excluded: list[dict[str, str]] = field(default_factory=list)


def _exclusion(store: CorpusStore, sample: Any) -> str | None:
    rights = store.get_rights(sample.rights_ref)
    if rights is None or not rights.approved:
        return "rights"
    wav = sample.checksums.get("wav")
    if not wav or store.is_deleted(wav) or not store.audio_path(wav).is_file():
        return "retention_deleted"
    return None


def export_bundle(
    store: CorpusStore, out: Path | str, *, split_id: str | None = None
) -> ExportBundle:
    target = Path(out)
    if target.exists() and any(target.iterdir()):
        raise ConfigError(
            "E-OUTPUT-EXISTS",
            "bundle directory is not empty",
            field="--out",
            found=str(target),
            required="a new or empty directory",
        )
    wanted: set[str] | None = None
    if split_id is not None:
        split = store.get_split(split_id)
        wanted = {e["sample_id"] for entries in split.roles.values() for e in entries}
    bundle = ExportBundle(str(target))
    payload: dict[str, bytes] = {}
    for sample in store.samples():
        if wanted is not None and sample.sample_id not in wanted:
            continue
        reason = _exclusion(store, sample)
        if reason is not None:
            bundle.excluded.append({"sample_id": sample.sample_id, "reason": reason})
            continue
        payload[f"samples/{sample.sample_id}.json"] = store.sample_bytes(sample.sample_id)
        wav = sample.checksums["wav"]
        payload[f"audio/{wav.removeprefix('sha256:')}.wav"] = store.read_audio(wav)
    for folder in ("rights", "voices", "manifests", "splits", "frozen"):
        for rel in store.relative_files(folder):
            if (
                split_id is not None
                and folder in ("splits", "frozen")
                and (PurePosixPath(rel).stem != split_id)
            ):
                continue
            payload[rel] = store.files.read(f"{ROOT}/{rel}")
    for rel in sorted(payload):
        write_bytes_atomic(target / rel, payload[rel])
        bundle.files.append(
            {"path": rel, "sha256": sha256_bytes(payload[rel]), "kind": KINDS[rel.split("/")[0]]}
        )
    manifest = {
        "schema_version": 1,
        "created_from_store": store.data_root.name,
        "files": bundle.files,
        "excluded": bundle.excluded,
    }
    write_bytes_atomic(target / "bundle.json", canonical_json(manifest))
    return bundle


def _safe(rel: str) -> str:
    path = PurePosixPath(rel)
    if path.is_absolute() or ".." in path.parts or path.parts[0] not in KINDS or "\\" in rel:
        raise BundleRefused(
            "E-BUNDLE-SCHEMA",
            "bundle path outside the bundle layout",
            field="files.path",
            found=rel,
            required="relative bundle path",
        )
    return rel


def import_bundle(bundle: Path | str, store: CorpusStore) -> ImportReport:
    """Verify every listed hash first, then write records byte-for-byte."""
    root = Path(bundle)
    try:
        manifest = json.loads((root / "bundle.json").read_text(encoding="utf-8"))
        files = manifest["files"]
    except (OSError, ValueError, KeyError) as exc:
        raise BundleRefused(
            "E-BUNDLE-SCHEMA",
            f"bundle.json unreadable: {exc}",
            field="bundle.json",
            found=str(root.name),
            required="schema_version 1",
        ) from exc
    contents: dict[str, bytes] = {}
    for entry in files:
        rel = _safe(entry["path"])
        path = root / rel
        data = path.read_bytes() if path.is_file() else b""
        if sha256_bytes(data) != entry["sha256"]:
            raise BundleRefused(
                "E-BUNDLE-HASH",
                "bundle file failed hash verification",
                field=rel,
                found=sha256_bytes(data),
                required=entry["sha256"],
            )
        contents[rel] = data
    report = ImportReport()
    for rel, data in contents.items():
        kind = rel.split("/")[0]
        if kind == "audio" and store.is_deleted(sha256_bytes(data)):
            report.refused.append({"path": rel, "code": "E-RETENTION-DELETED"})
            continue
        dest = f"{ROOT}/{rel}"
        if store.files.exists(dest):
            if store.files.read(dest) == data:
                report.unchanged += kind == "samples"
                continue
            if kind in ("samples", "frozen"):
                raise CorpusRefused(
                    "E-CORPUS-STATE",
                    "bundle record differs from the store",
                    field=rel,
                    found="different bytes",
                    required="identical",
                )
        store.files.put(dest, data, force=True)
        if kind == "samples":
            report.imported += 1
            report.sample_ids.append(PurePosixPath(rel).stem)
    return report
