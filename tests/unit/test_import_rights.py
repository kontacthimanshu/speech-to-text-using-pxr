"""T085 - human import with rights, speaker hashes, evidence eligibility, no transcript logging."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from pare.corpus.coverage import vocabulary_coverage
from pare.corpus.importer import evidence_eligible, import_samples
from pare.corpus.registry import CorpusStore
from pare.corpus.rights import RightsRecord, load_rights

ROOT = Path(__file__).resolve().parents[2]
WORDS = {"yes": ["0a7c2a8d", "1b2c3d4e"], "no": ["0a7c2a8d", "2c3d4e5f", "3d4e5f60"]}


def test_import_registers_human_samples(
    tmp_path: Path,
    make_speech_commands: Any,
    caplog: pytest.LogCaptureFixture,
    small_manifest: Any,
) -> None:
    caplog.set_level(logging.DEBUG)
    src = make_speech_commands(tmp_path / "sc", WORDS)
    store = CorpusStore(tmp_path / "data")
    rights = load_rights(ROOT / "configs" / "rights" / "speech-commands.toml")
    report = import_samples(src, rights, store)
    assert report.imported == 5 and not report.refused
    samples = list(store.samples())
    assert {s.source_type for s in samples} == {"human"}
    assert {s.identity_group for s in samples} == {f"sc-{h}" for hs in WORDS.values() for h in hs}
    for s in samples:
        assert s.rights_ref == "rights_speech_commands_v002"
        assert s.synthesis_settings["original_filename"].endswith(".wav")
        assert evidence_eligible(s, store)
    assert "yes" not in caplog.text.lower()  # neither transcripts nor labelled paths are logged
    coverage = {c.item: c for c in vocabulary_coverage(store, small_manifest)}
    assert set(coverage) == {"yes", "no"}  # word targets of the manifest
    assert coverage["yes"].speakers == 2 and coverage["yes"].clips == 2
    assert coverage["no"].speakers == 3 and coverage["no"].clips == 3
    assert coverage["yes"].covered and coverage["yes"].accents == {"en-US": 2}


def test_unapproved_or_missing_rights_excluded(tmp_path: Path, make_speech_commands: Any) -> None:
    src = make_speech_commands(tmp_path / "sc", {"yes": ["0a7c2a8d"]})
    store = CorpusStore(tmp_path / "data")
    pending = RightsRecord(
        rights_id="rights_pending",
        kind="dataset_licence",
        licence_id="?",
        attribution="unknown",
        source_url="https://example.invalid",
        retention_policy="retain",
        rights_status="pending",
    )
    import_samples(src, pending, store)
    (sample,) = store.samples()
    assert not evidence_eligible(sample, store)
    store2 = CorpusStore(tmp_path / "data2")
    import_samples(src, None, store2)
    (sample2,) = store2.samples()
    assert sample2.rights_ref is None and not evidence_eligible(sample2, store2)


def test_missing_source_directory_is_refused(tmp_path: Path) -> None:
    from pare.corpus.importer import import_samples
    from pare.corpus.registry import CorpusStore
    from pare.errors import ConfigError

    with pytest.raises(ConfigError) as info:
        import_samples(tmp_path / "absent", None, CorpusStore(tmp_path / "data"))
    assert info.value.code == "E-ARGS" and info.value.found == "absent"
