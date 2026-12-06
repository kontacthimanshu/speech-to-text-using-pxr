"""T010 - dictionary builder (data-model §3, contracts/cli.md §3)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.corpus.freeze import mark_compromised
from pare.corpus.pxr_store import CorpusPxr
from pare.corpus.registry import CorpusStore
from pare.dictionary.builder import build_dictionary
from pare.dictionary.format import load_dictionary
from pare.errors import DictionaryRefused
from pare.tools.recognition_fixtures import FixtureItem, FixtureVoice, build_store, freeze_roles
from pare.vocabulary import Vocabulary, load_vocabulary

V1 = FixtureVoice("fixture:v1", "fx-v1", 120.0, 1.0)
V2 = FixtureVoice("fixture:v2", "fx-v2", 210.0, 1.12)
WORDS = ("bed", "bad", "house")


def _vocab(tmp_path: Path, words: tuple[str, ...] = WORDS) -> Vocabulary:
    blocks = "\n".join(
        f'[[words]]\nword_id = "{w}"\nconfusable_with = []\nhuman_sources = []\n' for w in words
    )
    path = tmp_path / "vocab.toml"
    path.write_text(
        f'vocabulary_id = "t3"\nversion = "1.0.0"\nlexicon = "lexicon-phase2"\n'
        f'word_count = {len(words)}\noov_words = ["table"]\n\n{blocks}',
        encoding="utf-8",
    )
    return load_vocabulary(path)


def _items(words: tuple[str, ...] = WORDS) -> list[FixtureItem]:
    items = []
    for word in words:
        for voice in (V1, V2):
            items += [FixtureItem(word, voice, "reference", rate, seed=1) for rate in (0.9, 1.1)]
            items.append(FixtureItem(word, voice, "test", 1.0, seed=2))
    items.append(FixtureItem("table", V1, "reference", 1.0, seed=3))  # not a vocabulary word
    return items


@pytest.fixture(scope="module")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Any]:
    root = tmp_path_factory.mktemp("corpus")
    _, frozen = build_store(root, _items())
    return root, frozen


def test_builds_from_reference_role_only_in_sorted_order(
    corpus: tuple[Path, Any], tmp_path: Path
) -> None:
    root, frozen = corpus
    store = CorpusStore(root)
    build = build_dictionary(
        frozen, _vocab(tmp_path), store, dictionary_id="d1", out_dir=tmp_path / "out"
    )
    loaded = load_dictionary(build.path)
    assert build.path == tmp_path / "out" / "d1.pxrdict"
    refs = {e["sample_id"] for e in frozen.roles["reference"]}
    assert {t.sample_id for t in loaded.templates} < refs  # the OOV reference item is ignored
    assert len(loaded.templates) == 12  # 3 words x 2 voices x 2 reference realisations
    assert all(store.get_sample(t.sample_id).split == "reference" for t in loaded.templates)
    keys = [(t.word_id, t.voice_id, t.sample_id) for t in loaded.templates]
    assert keys == sorted(keys)
    assert loaded.counts_by("word_id") == {"bad": 4, "bed": 4, "house": 4}
    assert all(t.template_id == f"{t.word_id}/{t.voice_id}/{t.sample_id}" for t in loaded.templates)
    header = loaded.header
    assert (header.split_id, header.split_frozen_sha256) == ("fixture", frozen.frozen_sha256)
    assert header.feature_config_id == "pare-logmel-ref-v1"
    assert header.mapping_id == "pare-gray-fixed-v1"
    assert header.partial is False
    assert build.report["ignored"] == [
        {"sample_id": build.report["ignored"][0]["sample_id"], "reason": "not_in_vocabulary"}
    ]


def test_templates_equal_the_decoded_pxr(corpus: tuple[Path, Any], tmp_path: Path) -> None:
    root, frozen = corpus
    store = CorpusStore(root)
    build = build_dictionary(frozen, _vocab(tmp_path), store, dictionary_id="d2", out_dir=tmp_path)
    loaded = load_dictionary(build.path)
    pxr = CorpusPxr(root)
    for entry in loaded.templates:
        decoded = pxr.read(store.get_sample(entry.sample_id))
        assert np.array_equal(loaded.matrix(entry.template_id), decoded.gray)
        assert entry.pxr_sha256 == decoded.pxr_sha256


def test_unfrozen_split_is_refused(corpus: tuple[Path, Any], tmp_path: Path) -> None:
    root, _ = corpus
    with pytest.raises(DictionaryRefused) as err:
        build_dictionary(
            "no-such-split",
            _vocab(tmp_path),
            CorpusStore(root),
            dictionary_id="x",
            out_dir=tmp_path,
        )
    assert err.value.code == "E-DICT-SPLIT"


def test_compromised_split_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "c"
    store, frozen = build_store(root, _items(("bed",)), split_id="soon-compromised")
    mark_compromised("soon-compromised", store, "test")
    with pytest.raises(DictionaryRefused) as err:
        build_dictionary(
            frozen, _vocab(tmp_path, ("bed",)), store, dictionary_id="x", out_dir=tmp_path
        )
    assert err.value.code == "E-DICT-SPLIT"


def test_missing_word_is_refused_unless_partial(corpus: tuple[Path, Any], tmp_path: Path) -> None:
    root, frozen = corpus
    vocab = _vocab(tmp_path, (*WORDS, "mouse"))
    with pytest.raises(DictionaryRefused) as err:
        build_dictionary(frozen, vocab, CorpusStore(root), dictionary_id="m", out_dir=tmp_path)
    assert err.value.code == "E-DICT-MISSING-WORD"
    assert "mouse" in str(err.value.found)
    build = build_dictionary(
        frozen, vocab, CorpusStore(root), dictionary_id="m", out_dir=tmp_path, partial=True
    )
    assert build.header.partial is True
    assert build.report["missing_words"] == ["mouse"]


def test_cross_word_near_duplicate_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "dup"
    store, _ = build_store(root, _items(("bed", "bad")), split_id="pre")
    # Relabel a copy of a "bed" reference recording as "bad": same audio, different word.
    bed = next(s for s in store.samples() if s.normalized_text == "bed" and s.split == "reference")
    fake = bed.model_copy(
        update={"sample_id": "smp_mislabelled", "normalized_text": "bad", "intended_text": "bad"}
    )
    store.put_sample(fake)
    roles = {r: [s for s in store.samples() if s.split == r] for r in ("reference", "test")}
    frozen = freeze_roles(store, "dup", roles)
    with pytest.raises(DictionaryRefused) as err:
        build_dictionary(
            frozen, _vocab(tmp_path, ("bed", "bad")), store, dictionary_id="x", out_dir=tmp_path
        )
    assert err.value.code == "E-DICT-CROSSDUP"


def test_build_reads_only_pxr_sidecars_and_records(
    corpus: tuple[Path, Any], tmp_path: Path, file_access_recorder: Any
) -> None:
    root, frozen = corpus
    vocab = _vocab(tmp_path)
    file_access_recorder.paths = []
    build_dictionary(frozen, vocab, CorpusStore(root), dictionary_id="a", out_dir=tmp_path / "o")
    opened = [Path(p) for p in file_access_recorder.paths if Path(p).suffix]
    suffixes = {p.suffix.lower() for p in opened}
    assert not suffixes & {".wav", ".npy", ".pcm16", ".pcm"}
    assert ".pxr" in suffixes


def test_a_stale_frozen_manifest_is_refused(corpus: tuple[Path, Any], tmp_path: Path) -> None:
    """The caller's frozen manifest must be the stored one (FR-209: no silent substitution)."""
    root, frozen = corpus
    stale = frozen.model_copy(update={"frozen_sha256": "sha256:" + "0" * 64})
    with pytest.raises(DictionaryRefused) as err:
        build_dictionary(
            stale, _vocab(tmp_path), CorpusStore(root), dictionary_id="x", out_dir=tmp_path
        )
    assert err.value.code == "E-DICT-SPLIT" and "differs" in err.value.message


def test_the_template_limit_is_checked_before_reading_more(
    corpus: tuple[Path, Any], tmp_path: Path
) -> None:
    from pare.config.schemas import RecognitionLimits
    from pare.errors import RecognitionRefused

    root, frozen = corpus
    with pytest.raises(RecognitionRefused) as err:
        build_dictionary(
            frozen,
            _vocab(tmp_path),
            CorpusStore(root),
            dictionary_id="x",
            out_dir=tmp_path,
            limits=RecognitionLimits(max_templates=3),
        )
    assert err.value.code == "E-LIMIT-DICT"


def test_held_out_voices_never_contribute_templates(tmp_path: Path) -> None:
    """FR-224: a fixed-role voice's samples are ignored even if they sit in the reference role."""
    from pare.dictionary.builder import word_of

    root = tmp_path / "h"
    store, frozen = build_store(root, _items(("bed",)))
    first = store.get_sample(frozen.roles["reference"][0]["sample_id"])
    settings = {**first.synthesis_settings, "fixed_role": "test"}
    store.put_sample(first.model_copy(update={"synthesis_settings": settings}))
    build = build_dictionary(
        frozen, _vocab(tmp_path, ("bed",)), store, dictionary_id="h", out_dir=tmp_path
    )
    reasons = {i["sample_id"]: i["reason"] for i in build.report["ignored"]}
    assert reasons[first.sample_id] == "fixed_role_voice"
    assert word_of(first.model_copy(update={"target_kind": "non_speech"})) is None
