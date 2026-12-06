"""T011 - trials for rejection fitting and evaluation (data-model §7)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pare.corpus.registry import CorpusStore
from pare.errors import CorpusRefused
from pare.evaluation.trials import Trial, build_trials, fitting_trials, trials_sha256
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes
from pare.tools.recognition_fixtures import FixtureItem, FixtureVoice, build_store, item_sample
from pare.vocabulary import Vocabulary, load_vocabulary

ENROLLED = FixtureVoice("fixture:v1", "fx-v1", 120.0, 1.0)
HELD_OUT_VAL = FixtureVoice("fixture:hv", "fx-hv", 150.0, 0.95, fixed_role="validation")
HELD_OUT_TEST = FixtureVoice("fixture:ht", "fx-ht", 180.0, 1.05, fixed_role="test")


def _vocab(tmp_path: Path) -> Vocabulary:
    path = tmp_path / "v.toml"
    path.write_text(
        'vocabulary_id = "t2"\nversion = "1.0.0"\nlexicon = "lexicon-phase2"\nword_count = 2\n'
        'oov_words = ["table"]\n\n[[words]]\nword_id = "bed"\n\n[[words]]\nword_id = "house"\n',
        encoding="utf-8",
    )
    return load_vocabulary(path)


ITEMS = [
    FixtureItem("bed", ENROLLED, "reference", 1.0),
    FixtureItem("bed", ENROLLED, "validation", 0.9),
    FixtureItem("house", ENROLLED, "validation", 1.1),
    FixtureItem("table", ENROLLED, "validation", 1.0),
    FixtureItem("white", None, "validation", seed=4, kind="non_speech"),
    FixtureItem("bed", HELD_OUT_VAL, "validation", 1.0),
    FixtureItem("bed", ENROLLED, "test", 1.05),
    FixtureItem("house", HELD_OUT_TEST, "test", 1.0),
    FixtureItem("silence", None, "test", seed=5, kind="non_speech"),
]


@pytest.fixture(scope="module")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> tuple[CorpusStore, Any]:
    return build_store(tmp_path_factory.mktemp("trials"), ITEMS)


def _id(item: FixtureItem) -> str:
    return item_sample(item)[0].sample_id


def test_validation_trials_fields_and_order(
    corpus: tuple[CorpusStore, Any], tmp_path: Path
) -> None:
    store, frozen = corpus
    trials = build_trials(frozen, "validation", store, _vocab(tmp_path))
    assert [t.sample_id for t in trials] == sorted(t.sample_id for t in trials)
    by_id = {t.sample_id: t for t in trials}
    assert len(trials) == 5
    bed = by_id[_id(ITEMS[1])]
    assert (bed.truth, bed.category, bed.source, bed.speaker) == (
        "bed",
        "invocab",
        "synthetic",
        "fx-v1",
    )
    assert (bed.condition, bed.role) == ("clean", "validation")
    oov = by_id[_id(ITEMS[3])]
    assert (oov.truth, oov.category) == ("__oov__", "oov")
    noise = by_id[_id(ITEMS[4])]
    assert (noise.truth, noise.category, noise.source) == (
        "__nonspeech__",
        "nonspeech",
        "synthetic",
    )
    unseen = by_id[_id(ITEMS[5])]
    assert unseen.source == "synthetic_unseen"


def test_test_trials_mark_fixed_role_voices_unseen(
    corpus: tuple[CorpusStore, Any], tmp_path: Path
) -> None:
    store, frozen = corpus
    trials = build_trials(frozen, "test", store, _vocab(tmp_path))
    sources = {t.sample_id: t.source for t in trials}
    assert sources[_id(ITEMS[7])] == "synthetic_unseen"
    assert sources[_id(ITEMS[6])] == "synthetic"
    assert {t.role for t in trials} == {"test"}


def test_fitting_filter_keeps_enrolled_validation_only(
    corpus: tuple[CorpusStore, Any], tmp_path: Path
) -> None:
    store, frozen = corpus
    vocab = _vocab(tmp_path)
    val = build_trials(frozen, "validation", store, vocab)
    test = build_trials(frozen, "test", store, vocab)
    kept = fitting_trials([*val, *test])
    assert kept == [t for t in val if t.source != "synthetic_unseen"]
    assert len(kept) == 4


def test_trials_hash_is_canonical(corpus: tuple[CorpusStore, Any], tmp_path: Path) -> None:
    store, frozen = corpus
    trials = build_trials(frozen, "validation", store, _vocab(tmp_path))
    expected = sha256_bytes(canonical_json([t.model_dump(mode="json") for t in trials]))
    assert trials_sha256(trials) == expected
    assert isinstance(trials[0], Trial)


def test_unfrozen_split_is_refused(corpus: tuple[CorpusStore, Any], tmp_path: Path) -> None:
    store, _ = corpus
    with pytest.raises(CorpusRefused):
        build_trials("not-frozen", "test", store, _vocab(tmp_path))


def test_explicit_trial_source_wins(corpus: tuple[CorpusStore, Any], tmp_path: Path) -> None:
    store, frozen = corpus
    sid = _id(ITEMS[8])
    sample = store.get_sample(sid)
    settings = {**sample.synthesis_settings, "trial_source": "real_noise"}
    store.put_sample(sample.model_copy(update={"synthesis_settings": settings}))
    try:
        trials = build_trials(frozen, "test", store, _vocab(tmp_path))
        assert {t.sample_id: t.source for t in trials}[sid] == "real_noise"
    finally:
        store.put_sample(sample)
