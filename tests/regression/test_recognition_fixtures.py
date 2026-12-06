"""T018 - the committed recognition fixture corpus is intact and reproducible."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pare.audio.encode import pcm16_wav_bytes
from pare.corpus.freeze import load_frozen
from pare.corpus.pxr_store import CorpusPxr
from pare.corpus.registry import CorpusStore
from pare.provenance.hashing import sha256_bytes, sha256_file
from pare.tools.recognition_fixtures import (
    FIXTURE_SPLIT,
    SR,
    fixture_items,
    item_sample,
    synth_word,
)
from pare.vocabulary import load_vocabulary

ROOT = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"
HASHES = json.loads((ROOT / "hashes.json").read_text(encoding="utf-8"))


def test_counts_match_the_declared_design() -> None:
    samples = HASHES["samples"].values()
    assert HASHES["n_samples"] == len(fixture_items()) == 136
    splits = [s["split"] for s in samples]
    # 3 enrolled voices x 6 words x (3 ref + 1 val + 2 test) + OOV + test-only voice + noise
    assert splits.count("reference") == 54
    assert splits.count("validation") == 18 + 3 + 4
    assert splits.count("test") == 36 + 3 + 12 + 2 + 4


def test_frozen_split_and_vocabulary_load() -> None:
    store = CorpusStore(ROOT)
    frozen = load_frozen(FIXTURE_SPLIT, store)
    assert frozen.frozen_sha256 == HASHES["frozen_sha256"]
    assert store.get_split(FIXTURE_SPLIT).status == "frozen"
    vocab = load_vocabulary(ROOT / "vocabulary.toml")
    assert vocab.word_ids == ["bed", "bad", "house", "mouse", "yes", "no"]


def test_every_audio_and_pxr_file_matches_its_pinned_hash() -> None:
    store = CorpusStore(ROOT)
    pxr = CorpusPxr(ROOT)
    for sample in store.samples():
        pinned = HASHES["samples"][sample.sample_id]
        assert sample.checksums["wav"] == pinned["wav"]
        assert store.audio_verifies(pinned["wav"])
        assert sha256_file(pxr.pxr_path(sample)) == pinned["pxr"]
        assert pxr.read(sample).pxr_sha256 == pinned["pxr"]


@pytest.mark.parametrize("index", [0, 5, 37, 110, 129, 135])
def test_generator_is_deterministic(index: int) -> None:
    item = fixture_items()[index]
    sample, wav = item_sample(item)
    assert sha256_bytes(wav) == HASHES["samples"][sample.sample_id]["wav"]


def test_synthesizer_repeats_exactly() -> None:
    voice = fixture_items()[0].voice
    assert voice is not None
    a = pcm16_wav_bytes(synth_word("house", voice, rate=1.0, seed=3), SR)
    b = pcm16_wav_bytes(synth_word("house", voice, rate=1.0, seed=3), SR)
    c = pcm16_wav_bytes(synth_word("house", voice, rate=1.0, seed=4), SR)
    assert a == b != c
