"""T035 - the fitted rejection rule on the fixture corpus (spec US2 scenarios)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.config.loader import config_from_dict
from pare.corpus.registry import CorpusStore
from pare.dictionary.format import DictionaryHeader, load_dictionary, write_dictionary
from pare.errors import RecognitionRefused
from pare.evaluation.trials import build_trials
from pare.matching import get_matcher
from pare.recognition import recognise
from pare.recognition.fitting import fit_on_split, score_trials
from pare.recognition.rejection import RejectionRule
from pare.tools.recognition_fixtures import FIXTURE_SPLIT
from pare.vocabulary import load_vocabulary

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


@pytest.fixture(scope="module")
def fitted(recognition_fixture_dictionary: Any) -> tuple[RejectionRule, list[Any]]:
    store = CorpusStore(FIXTURES)
    vocab = load_vocabulary(FIXTURES / "vocabulary.toml")
    cfg = config_from_dict({}, Path.cwd())
    rule, _ = fit_on_split(
        FIXTURE_SPLIT,
        store,
        vocab,
        recognition_fixture_dictionary,
        matcher=get_matcher("pare-dtw-slope2-v1"),
        cfg=cfg,
        fitted_at="2026-12-05",
    )
    tests = build_trials(FIXTURE_SPLIT, "test", store, vocab)
    scores = score_trials(
        tests,
        store,
        recognition_fixture_dictionary,
        matcher=get_matcher("pare-dtw-slope2-v1"),
        cfg=cfg,
        rule=rule,
    )
    return rule, scores


def test_rule_is_fitted_on_validation_only(fitted: Any) -> None:
    rule, _ = fitted
    assert rule.fit_split_id == FIXTURE_SPLIT
    assert rule.representation == "primary:pxr" and rule.state == "fitted"
    assert rule.fit_report["n_invocab"] == 18 and rule.fit_report["n_unknown"] == 7


def test_every_non_speech_trial_is_rejected(fitted: Any) -> None:
    rule, scores = fitted
    nonspeech = [s for s in scores if s.category == "nonspeech"]
    assert len(nonspeech) == 4
    for s in nonspeech:
        outcome, reason = rule.decide(s.status, s.d1, s.margin)
        assert outcome == "rejected", s
        assert reason in ("no_speech", "out_of_vocabulary_or_low_similarity")


def test_oov_words_are_rejected(fitted: Any) -> None:
    rule, scores = fitted
    oov = [s for s in scores if s.category == "oov"]
    assert len(oov) == 5
    assert all(rule.decide(s.status, s.d1, s.margin)[0] == "rejected" for s in oov)


def test_enrolled_in_vocabulary_trials_are_mostly_recognised(fitted: Any) -> None:
    rule, scores = fitted
    enrolled = [s for s in scores if s.category == "invocab" and s.source == "synthetic"]
    assert len(enrolled) == 36
    good = [s for s in enrolled if rule.decide(s.status, s.d1, s.margin) == ("recognised", None)]
    assert all(s.top_word == s.truth for s in good)
    # Fixture-sized sanity floor (75%); the SC-201/SC-203 thresholds apply to the real corpus.
    assert len(good) >= 27


def test_too_short_clip_is_duration_out_of_range(
    fitted: Any, recognition_fixture_dictionary: Any, decoded_gray: Any
) -> None:
    rule, _ = fitted
    gray = np.zeros((80, 300), dtype=np.uint8)
    gray[:, 100:110] = 200  # 10 active frames < 15 (0.15 s)
    result = recognise(decoded_gray(gray), recognition_fixture_dictionary, rule=rule)
    assert (result.outcome, result.reason) == ("rejected", "duration_out_of_range")
    assert result.candidates == [] and result.word is None


def test_near_tie_is_uncertain_low_margin_with_both_words(
    fitted: Any, recognition_fixture_dictionary: Any, recognition_fixture_samples: Any
) -> None:
    rule, _ = fitted
    strict = rule.model_copy(update={"tau_margin": 1e9, "tau_distance": 1e9})
    _, pxr, _ = next(
        t for t in recognition_fixture_samples["test"] if t[0].normalized_text == "bed"
    )
    result = recognise(pxr, recognition_fixture_dictionary, rule=strict)
    assert (result.outcome, result.reason) == ("uncertain", "low_margin")
    assert result.word is None and len(result.candidates) >= 2
    assert result.margin is not None and result.margin < strict.tau_margin
    assert result.versions.rejection_rule_id == "pare-reject-v1"


def test_exact_tie_with_a_rule_is_uncertain_and_ordered_by_word(
    fitted: Any,
    recognition_fixture_dictionary: Any,
    recognition_fixture_samples: Any,
    tmp_path: Path,
) -> None:
    rule, _ = fitted
    source = recognition_fixture_dictionary
    first = source.templates[0]
    header = DictionaryHeader(
        dictionary_id="tie",
        vocabulary_id="t",
        vocabulary_sha256="sha256:" + "0" * 64,
        split_id="s",
        split_frozen_sha256="sha256:" + "1" * 64,
        feature_config_id=source.header.feature_config_id,
        mapping_id=source.header.mapping_id,
        builder_version="test",
    )
    block = source.matrix(first.template_id)
    write_dictionary(
        tmp_path / "tie.pxrdict",
        header,
        [
            (
                first.model_copy(
                    update={"word_id": w, "template_id": f"{w}/x/{w}", "sample_id": w}
                ),
                block,
            )
            for w in ("zeta", "alpha", "mid")
        ],
    )
    tie = load_dictionary(tmp_path / "tie.pxrdict")
    lenient = rule.model_copy(
        update={
            "dictionary_sha256": tie.header.content_sha256,
            "tau_distance": 1e9,
            "tau_margin": 0.0,
        }
    )
    _, pxr, _ = next(t for t in recognition_fixture_samples["test"] if t[0].target_kind == "word")
    result = recognise(pxr, tie, rule=lenient)
    assert (result.outcome, result.reason) == ("uncertain", "low_margin")
    assert [c.word for c in result.candidates] == ["alpha", "mid", "zeta"]


def test_rule_for_another_matcher_is_refused(
    fitted: Any, recognition_fixture_dictionary: Any, recognition_fixture_samples: Any
) -> None:
    rule, _ = fitted
    _, pxr, _ = recognition_fixture_samples["test"][0]
    with pytest.raises(RecognitionRefused) as err:
        recognise(
            pxr, recognition_fixture_dictionary, rule=rule, matcher=get_matcher("pare-segmean-v1")
        )
    assert err.value.code == "E-REJECT-MISMATCH"


def test_fitting_on_the_test_role_is_refused(recognition_fixture_dictionary: Any) -> None:
    with pytest.raises(RecognitionRefused) as err:
        fit_on_split(
            FIXTURE_SPLIT,
            CorpusStore(FIXTURES),
            load_vocabulary(FIXTURES / "vocabulary.toml"),
            recognition_fixture_dictionary,
            matcher=get_matcher("pare-dtw-slope2-v1"),
            cfg=config_from_dict({}, Path.cwd()),
            role="test",
        )
    assert err.value.code == "E-REJECT-SPLIT"
