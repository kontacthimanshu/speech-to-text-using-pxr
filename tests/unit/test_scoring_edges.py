"""Edge behaviour of trial scoring, the representations and batch recognition (FR-216, R2-012).

A refusal or a crash on one trial is an outcome that is counted (SC-204), never an aborted run;
an unknown representation or missing real noise is refused; batch recognition gives the same
results in input order whatever the number of workers."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.config.loader import config_from_dict
from pare.corpus.pxr_store import CorpusPxr
from pare.corpus.registry import CorpusStore
from pare.dictionary.builder import build_dictionary
from pare.dictionary.format import load_dictionary
from pare.errors import ConfigError
from pare.evaluation.representations import NoiseBank, check_representation, waveform_frames
from pare.evaluation.scoring import TrialScorer
from pare.evaluation.trials import build_trials
from pare.matching.base import WordScore
from pare.matching.registry import get_matcher
from pare.recognition import recognise_batch
from pare.recognition.service import margin_of
from pare.vocabulary import load_vocabulary

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


@pytest.fixture(scope="module")
def setup(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    root = tmp_path_factory.mktemp("edges") / "data"
    shutil.copytree(FIXTURES, root)
    store = CorpusStore(root)
    vocab = load_vocabulary(root / "vocabulary.toml")
    build = build_dictionary(
        "fixture-v1", vocab, store, dictionary_id="fx", out_dir=root.parent / "dicts"
    )
    return {
        "root": root,
        "store": store,
        "vocab": vocab,
        "dictionary": load_dictionary(build.path),
        "cfg": config_from_dict({}, root.parent),
    }


def _scorer(setup: dict[str, Any], representation: str = "primary:pxr") -> TrialScorer:
    return TrialScorer(
        representation,
        setup["store"],
        setup["dictionary"],
        matcher=get_matcher("pare-dtw-slope2-v1"),
        cfg=setup["cfg"],
    )


def _test_trial(setup: dict[str, Any], index: int = 0) -> Any:
    trials = build_trials("fixture-v1", "test", setup["store"], setup["vocab"])
    return [t for t in trials if t.category == "invocab"][index]


def test_a_refused_trial_is_a_counted_outcome(setup: dict[str, Any]) -> None:
    trial = _test_trial(setup, 0)
    sample = setup["store"].get_sample(trial.sample_id)
    pxr = CorpusPxr(setup["root"]).pxr_path(sample)
    saved = pxr.read_bytes()
    pxr.unlink()
    try:
        outcome = _scorer(setup).score(trial)
    finally:
        pxr.write_bytes(saved)
    assert outcome.outcome == "refused" and outcome.status == "refused"
    assert outcome.error == "E-CORPUS-STATE"
    assert outcome.candidates == () and outcome.latency_ms >= 0.0


def test_an_unexpected_exception_is_a_counted_crash(
    setup: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    scorer = _scorer(setup)

    def boom(*_: Any, **__: Any) -> Any:
        raise RuntimeError("synthetic crash")

    monkeypatch.setattr(scorer, "_primary", boom)
    outcome = scorer.score(_test_trial(setup, 1))
    assert outcome.outcome == "error" and outcome.status == "error"
    assert outcome.error == "RuntimeError"
    assert outcome.to_dict()["error"] == outcome.error


def test_unknown_representation_is_refused() -> None:
    with pytest.raises(ConfigError) as err:
        check_representation("baseline:mfcc")
    assert err.value.code == "E-CONFIG-INVALID" and err.value.field == "representation"


def test_waveform_shorter_than_one_frame_is_padded_to_one_frame() -> None:
    frames = waveform_frames(np.ones(100))
    assert frames.shape == (1, 400)
    assert np.array_equal(frames[0, :100], np.ones(100)) and not frames[0, 100:].any()


def test_real_noise_condition_needs_real_noise_clips(setup: dict[str, Any]) -> None:
    bank = NoiseBank.from_store(setup["store"])  # the fixture corpus has no real noise
    assert bank.background == ()
    with pytest.raises(ValueError, match="bg10db"):
        bank.mix(np.zeros(16000), "bg10db", "smp_x")
    assert np.array_equal(bank.mix(np.ones(4), "clean", "smp_x"), np.ones(4))


def test_margin_is_undefined_without_a_rival_or_with_a_zero_distance() -> None:
    a = WordScore("bed", 0.0, 0.0, "bed/v/s")
    b = WordScore("bad", 2.0, 2.0, "bad/v/s")
    assert margin_of([]) is None
    assert margin_of([b]) is None
    assert margin_of([a, b]) is None
    assert margin_of([WordScore("bed", 1.0, 1.0, "t"), b]) == pytest.approx(1.0)


def test_batch_results_are_in_input_order_whatever_the_jobs(setup: dict[str, Any]) -> None:
    store, pxr = setup["store"], CorpusPxr(setup["root"])
    trials = build_trials("fixture-v1", "test", store, setup["vocab"])[:4]
    paths = [pxr.pxr_path(store.get_sample(t.sample_id)) for t in trials]
    one = [r.to_json() for r in recognise_batch(paths, setup["dictionary"], jobs=1)]
    two = [r.to_json() for r in recognise_batch(paths, setup["dictionary"], jobs=2)]
    assert one == two and len(one) == 4
