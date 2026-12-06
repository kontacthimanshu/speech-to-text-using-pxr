"""T063 - feature sources of the four representations (R2-012)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.corpus.pxr_store import CorpusPxr
from pare.corpus.registry import CorpusStore
from pare.evaluation.representations import (
    NoiseBank,
    RepresentationSource,
    waveform_frames,
    waveform_utterance,
)
from pare.features import REFERENCE_CONFIG
from pare.matching import FeatureMatrix
from pare.quantize import from_gray

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


def _word_samples() -> list[Any]:
    store = CorpusStore(FIXTURES)
    return [s for s in store.samples() if s.target_kind == "word"][:6]


def test_quantized_float_equals_pxr_decoded_db_bit_for_bit() -> None:
    store, pxr = CorpusStore(FIXTURES), CorpusPxr(FIXTURES)
    primary = RepresentationSource("primary:pxr", store)
    ablation = RepresentationSource("ablation:quantized-float", store)
    for sample in _word_samples():
        decoded = pxr.read(sample)
        db_pxr = from_gray(decoded.gray, decoded.sidecar.mapping)
        a, b = primary.utterance(sample), ablation.utterance(sample)
        assert np.array_equal(a.features, b.features)
        assert a.span == b.span
        assert db_pxr.dtype == np.float32


def test_float_logmel_reads_the_npy(file_access_recorder: Any) -> None:
    store = CorpusStore(FIXTURES)
    source = RepresentationSource("baseline:float-logmel", store)
    sample = _word_samples()[0]
    file_access_recorder.paths = []
    utt = source.utterance(sample)
    opened = {Path(p).suffix for p in file_access_recorder.paths}
    assert ".npy" in opened and ".pxr" not in opened
    assert utt.features.shape[1] == 80 and utt.status == "ok"


def test_waveform_frames_and_rms_normalisation() -> None:
    x = np.sin(np.arange(16000) / 3.0) * np.linspace(0.01, 0.5, 16000)
    frames = waveform_frames(x)
    assert frames.shape == (1 + (16000 - 400) // 160, 400)
    np.testing.assert_array_equal(frames[1], x[160:560])
    utt = waveform_utterance(x)
    rms = np.sqrt(np.mean(utt.features.astype(np.float64) ** 2, axis=1))
    np.testing.assert_allclose(rms, 1.0, rtol=1e-5)
    assert utt.features.shape[1] == 400


def test_waveform_silence_is_no_speech() -> None:
    assert waveform_utterance(np.zeros(16000)).status == "no_speech"


def test_baselines_are_refused_by_recognise(recognition_fixture_dictionary: Any) -> None:
    from pare.recognition import recognise

    fm = FeatureMatrix(db=np.zeros((80, 30), np.float32), frame_hop_s=0.01, representation="x")
    with pytest.raises(TypeError):
        recognise(fm, recognition_fixture_dictionary)  # type: ignore[arg-type]


def test_noise_conditions_are_seeded_and_at_10db() -> None:
    x = np.sin(np.arange(16000) / 3.0) * 0.3
    bank = NoiseBank(background=(np.random.default_rng(5).normal(size=40000),))
    for cond in ("white10db", "bg10db"):
        a = bank.mix(x, cond, "smp_a")  # type: ignore[arg-type]
        assert np.array_equal(a, bank.mix(x, cond, "smp_a"))  # type: ignore[arg-type]
        assert not np.array_equal(a, bank.mix(x, cond, "smp_b"))  # type: ignore[arg-type]
        noise = a - x
        snr = 10 * np.log10(np.mean(x**2) / np.mean(noise**2))
        assert snr == pytest.approx(10.0, abs=1e-9)
    with pytest.raises(ValueError):
        NoiseBank().mix(x, "bg10db", "smp_a")


def test_baseline_dictionary_has_the_same_templates(recognition_fixture_dictionary: Any) -> None:
    store = CorpusStore(FIXTURES)
    prepared = RepresentationSource("baseline:float-logmel", store).dictionary(
        recognition_fixture_dictionary
    )
    assert prepared.templates == recognition_fixture_dictionary.templates
    assert all(u.features.shape[1] == 80 for u in prepared.utterances)
    assert REFERENCE_CONFIG.config_id == recognition_fixture_dictionary.header.feature_config_id
