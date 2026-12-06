"""T023 - the recognition service (contracts/python-api.md ``pare.recognition``)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.corpus.registry import CorpusStore
from pare.dictionary.format import (
    DictionaryHeader,
    load_dictionary,
    write_dictionary,
)
from pare.errors import DictionaryRefused, RecognitionRefused
from pare.matching import get_matcher
from pare.recognition import recognise, recognise_batch

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


def _enrolled_tests(samples: Any) -> list[Any]:
    return [
        t
        for t in samples["test"]
        if t[0].target_kind == "word"
        and t[0].normalized_text in {"bed", "bad", "house", "mouse", "yes", "no"}
        and not t[0].synthesis_settings.get("fixed_role")
    ]


def test_every_enrolled_test_recording_ranks_first(
    recognition_fixture_dictionary: Any, recognition_fixture_samples: Any
) -> None:
    items = _enrolled_tests(recognition_fixture_samples)
    assert len(items) == 36
    for sample, pxr, _ in items:
        result = recognise(pxr, recognition_fixture_dictionary)
        assert result.candidates[0].word == sample.normalized_text, sample.sample_id
        assert result.input.kind == "pxr" and result.input.sidecar is True
        assert result.versions.matcher_id == "pare-dtw-slope2-v1"
        assert result.versions.frontend_id == "pare-frontend-v1"
        assert (
            result.versions.dictionary_sha256
            == recognition_fixture_dictionary.header.content_sha256
        )


def test_segmean_matcher_is_interchangeable(
    recognition_fixture_dictionary: Any, recognition_fixture_samples: Any
) -> None:
    _, pxr, _ = _enrolled_tests(recognition_fixture_samples)[0]
    result = recognise(pxr, recognition_fixture_dictionary, matcher=get_matcher("pare-segmean-v1"))
    assert result.versions.matcher_id == "pare-segmean-v1"
    assert len(result.candidates) == 3


def test_no_rule_never_recognises(
    recognition_fixture_dictionary: Any, recognition_fixture_samples: Any
) -> None:
    for _, pxr, _ in recognition_fixture_samples["test"]:
        result = recognise(pxr, recognition_fixture_dictionary)
        assert result.outcome != "recognised"
        assert result.versions.rejection_rule_id is None
        if result.outcome == "uncertain":
            assert result.reason is None and "no_rejection_rule" in result.quality_flags


def test_silence_is_rejected_as_no_speech(
    recognition_fixture_dictionary: Any, recognition_fixture_samples: Any
) -> None:
    silent = [t for t in recognition_fixture_samples["test"] if t[0].intended_text == "silence"]
    result = recognise(silent[0][1], recognition_fixture_dictionary)
    assert (result.outcome, result.reason, result.candidates) == ("rejected", "no_speech", [])


def test_wav_input_converts_with_phase1(
    recognition_fixture_dictionary: Any, recognition_fixture_samples: Any, tmp_path: Path
) -> None:
    sample, _, _ = _enrolled_tests(recognition_fixture_samples)[0]
    wav = tmp_path / "input.wav"
    shutil.copyfile(CorpusStore(FIXTURES).audio_path(sample.checksums["wav"]), wav)
    result = recognise(wav, recognition_fixture_dictionary, keep_pxr=tmp_path / "kept")
    assert result.input.kind == "wav"
    assert result.input.sha256 == sample.checksums["wav"]
    assert result.input.converted_with == "pare-logmel-ref-v1"
    assert result.candidates[0].word == sample.normalized_text
    assert (tmp_path / "kept" / "input.pxr").is_file()
    assert result.input.pxr_sha256 is not None and result.input.duration_s is not None


def test_pxr_without_sidecar_is_timing_unknown(
    recognition_fixture_dictionary: Any, recognition_fixture_samples: Any, tmp_path: Path
) -> None:
    _, pxr, _ = _enrolled_tests(recognition_fixture_samples)[0]
    bare = tmp_path / "bare.pxr"
    shutil.copyfile(pxr, bare)
    result = recognise(bare, recognition_fixture_dictionary)
    assert "timing_unknown" in result.quality_flags
    assert result.input.sidecar is False and result.input.duration_s is None
    assert result.alignment is not None and result.alignment.seconds is None


def _dictionary_like(
    source: Any,
    tmp_path: Path,
    name: str,
    *,
    feature_config_id: str = "pare-logmel-ref-v1",
    relabel: dict[str, str] | None = None,
) -> Any:
    header = DictionaryHeader(
        dictionary_id=name,
        vocabulary_id="t",
        vocabulary_sha256="sha256:" + "0" * 64,
        split_id="s",
        split_frozen_sha256="sha256:" + "1" * 64,
        feature_config_id=feature_config_id,
        mapping_id="pare-gray-fixed-v1",
        builder_version="test",
    )
    templates = []
    for entry in source.templates[:6]:
        word = (relabel or {}).get(entry.template_id, entry.word_id)
        new = entry.model_copy(
            update={"word_id": word, "template_id": f"{word}/{entry.voice_id}/{entry.sample_id}"}
        )
        templates.append((new, source.matrix(entry.template_id)))
    write_dictionary(tmp_path / f"{name}.pxrdict", header, templates)
    return load_dictionary(tmp_path / f"{name}.pxrdict")


def test_feature_config_mismatch_is_refused(
    recognition_fixture_dictionary: Any, recognition_fixture_samples: Any, tmp_path: Path
) -> None:
    other = _dictionary_like(
        recognition_fixture_dictionary, tmp_path, "other", feature_config_id="pare-logmel-other-v1"
    )
    _, pxr, _ = _enrolled_tests(recognition_fixture_samples)[0]
    with pytest.raises(DictionaryRefused) as err:
        recognise(pxr, other)
    assert err.value.code == "E-DICT-CONFIG"


def test_ties_are_ordered_by_word_id(
    recognition_fixture_dictionary: Any, recognition_fixture_samples: Any, tmp_path: Path
) -> None:
    first = recognition_fixture_dictionary.templates[0]
    # The same block under two words gives exactly equal distances.
    source = recognition_fixture_dictionary
    header = DictionaryHeader(
        dictionary_id="tie",
        vocabulary_id="t",
        vocabulary_sha256="sha256:" + "0" * 64,
        split_id="s",
        split_frozen_sha256="sha256:" + "1" * 64,
        feature_config_id="pare-logmel-ref-v1",
        mapping_id="pare-gray-fixed-v1",
        builder_version="test",
    )
    block = source.matrix(first.template_id)
    templates = [
        (
            first.model_copy(update={"word_id": w, "template_id": f"{w}/x/{w}", "sample_id": w}),
            block,
        )
        for w in ("zeta", "alpha", "mid")
    ]
    write_dictionary(tmp_path / "tie.pxrdict", header, templates)
    tie = load_dictionary(tmp_path / "tie.pxrdict")
    _, pxr, _ = _enrolled_tests(recognition_fixture_samples)[0]
    result = recognise(pxr, tie)
    assert [c.word for c in result.candidates] == ["alpha", "mid", "zeta"]
    assert len({c.distance_norm for c in result.candidates}) == 1


def test_input_over_10_seconds_is_refused(
    recognition_fixture_dictionary: Any, decoded_gray: Any
) -> None:
    gray = np.zeros((80, 1101), dtype=np.uint8)  # (400 + 1100*160) / 16000 = 11.025 s
    gray[:, 100:160] = 200
    with pytest.raises(RecognitionRefused) as err:
        recognise(decoded_gray(gray), recognition_fixture_dictionary)
    assert err.value.code == "E-LIMIT-INPUT"


def test_batch_keeps_input_order(
    recognition_fixture_dictionary: Any, recognition_fixture_samples: Any
) -> None:
    items = _enrolled_tests(recognition_fixture_samples)[:5]
    paths = [p for _, p, _ in items]
    results = list(recognise_batch(paths, recognition_fixture_dictionary, jobs=3))
    assert [r.candidates[0].word for r in results] == [s.normalized_text for s, _, _ in items]
    single = [recognise(p, recognition_fixture_dictionary).to_json() for p in paths]
    assert [r.to_json() for r in results] == single


def test_baseline_feature_matrices_are_refused_by_recognise(
    recognition_fixture_dictionary: Any,
) -> None:
    from pare.matching import FeatureMatrix

    fm = FeatureMatrix(
        db=np.zeros((80, 30), dtype=np.float32), frame_hop_s=0.01, representation="x"
    )
    with pytest.raises(TypeError):
        recognise(fm, recognition_fixture_dictionary)  # type: ignore[arg-type]
