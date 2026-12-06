"""T046 - two builds of the same frozen split give identical bytes and hashes (SC-207)."""

from __future__ import annotations

from pathlib import Path

from pare.corpus.registry import CorpusStore
from pare.dictionary.builder import build_dictionary
from pare.tools.recognition_fixtures import FIXTURE_SPLIT
from pare.vocabulary import load_vocabulary

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


def test_two_builds_are_byte_identical(tmp_path: Path) -> None:
    vocab = load_vocabulary(FIXTURES / "vocabulary.toml")
    store = CorpusStore(FIXTURES)
    a = build_dictionary(FIXTURE_SPLIT, vocab, store, dictionary_id="r", out_dir=tmp_path / "a")
    b = build_dictionary(FIXTURE_SPLIT, vocab, store, dictionary_id="r", out_dir=tmp_path / "b")
    assert a.header.content_sha256 == b.header.content_sha256
    for name in ("dictionary.json", "templates.u8"):
        assert (a.path / name).read_bytes() == (b.path / name).read_bytes()
    assert a.report == {**b.report, "dictionary_id": a.report["dictionary_id"]}
