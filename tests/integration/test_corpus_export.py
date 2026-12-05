"""T089 - export bundles: hash listing, byte-identical import, tamper and exclusion handling."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pare.corpus.exporter import export_bundle, import_bundle
from pare.corpus.registry import CorpusStore
from pare.errors import BundleRefused
from pare.provenance.retention import REGISTRY
from pare.provenance.store import ContentStore


def test_roundtrip_is_byte_identical(tmp_path: Path, fake_corpus: Any) -> None:
    bundle = export_bundle(fake_corpus, tmp_path / "bundle")
    manifest = json.loads((tmp_path / "bundle" / "bundle.json").read_text(encoding="utf-8"))
    kinds = {f["kind"] for f in manifest["files"]}
    assert {"sample", "audio", "rights", "voice", "manifest"} <= kinds
    assert all(f["sha256"].startswith("sha256:") for f in manifest["files"])
    assert bundle.excluded == []
    target = CorpusStore(tmp_path / "empty")
    report = import_bundle(tmp_path / "bundle", target)
    assert report.imported == len(list(fake_corpus.samples()))
    for sample in fake_corpus.samples():
        assert target.sample_bytes(sample.sample_id) == fake_corpus.sample_bytes(sample.sample_id)


def test_tampered_file_refused(tmp_path: Path, fake_corpus: Any) -> None:
    export_bundle(fake_corpus, tmp_path / "bundle")
    audio = next((tmp_path / "bundle" / "audio").iterdir())
    audio.write_bytes(audio.read_bytes()[:-1] + b"\x7f")
    target = CorpusStore(tmp_path / "empty")
    with pytest.raises(BundleRefused) as info:
        import_bundle(tmp_path / "bundle", target)
    assert info.value.code == "E-BUNDLE-HASH"
    assert list(target.samples()) == []  # nothing imported


def test_exclusions_for_rights_and_retention(tmp_path: Path, fake_corpus: Any) -> None:
    samples = sorted(fake_corpus.samples(), key=lambda s: s.sample_id)
    no_rights = samples[0].model_copy(update={"rights_ref": "rights_never_recorded"})
    fake_corpus.put_sample(no_rights)
    deleted = samples[1]
    ContentStore(fake_corpus.data_root).put(
        REGISTRY, (deleted.checksums["wav"] + "\n").encode(), force=True
    )
    bundle = export_bundle(fake_corpus, tmp_path / "bundle")
    reasons = {e["sample_id"]: e["reason"] for e in bundle.excluded}
    assert reasons[no_rights.sample_id] == "rights"
    assert reasons[deleted.sample_id] == "retention_deleted"
    manifest = json.loads((tmp_path / "bundle" / "bundle.json").read_text(encoding="utf-8"))
    assert manifest["excluded"] == bundle.excluded
    exported = {Path(f["path"]).stem for f in manifest["files"] if f["kind"] == "sample"}
    assert no_rights.sample_id not in exported and deleted.sample_id not in exported
