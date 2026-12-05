"""T083 - gain and noise augmentation with seeds and lineage."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.corpus.augment import add_noise, apply_gain, augment_sample
from pare.corpus.registry import CorpusStore


def _signal() -> np.ndarray:
    t = np.arange(16000) / 16000
    return 0.2 * np.sin(2 * np.pi * 440 * t)


def test_gain_exact() -> None:
    x = _signal()
    np.testing.assert_array_equal(apply_gain(x, -6.0), x * 10 ** (-6.0 / 20))


@pytest.mark.parametrize("snr", [20.0, 10.0, 0.0])
def test_noise_snr_and_seed(snr: float) -> None:
    x = _signal()
    y = add_noise(x, snr, seed=7)
    noise = y - x
    measured = 10 * np.log10(np.sum(x**2) / np.sum(noise**2))
    assert abs(measured - snr) <= 0.1
    np.testing.assert_array_equal(add_noise(x, snr, seed=7), y)
    assert not np.array_equal(add_noise(x, snr, seed=8), y)


def test_augment_sample_lineage(tmp_path: Path, make_sample: Any) -> None:
    store = CorpusStore(tmp_path / "data")
    parent = make_sample("smp_parent", "yes", "voice-g")
    store.register_audio_sample(parent, _signal())
    child = augment_sample(store.get_sample("smp_parent"), store, "noise", {"snr_db": 10.0}, seed=7)
    assert child.source_type == "augmented"
    assert child.identity_group == "voice-g" and child.intended_text == "yes"
    lineage = child.augmentation_lineage
    assert lineage.parent_sample_id == "smp_parent"
    assert lineage.family_id == store.get_sample("smp_parent").augmentation_lineage.family_id
    assert lineage.ops[-1].op == "noise" and lineage.ops[-1].params == {"snr_db": 10.0}
    assert lineage.ops[-1].seed == 7
    again = augment_sample(store.get_sample("smp_parent"), store, "noise", {"snr_db": 10.0}, seed=7)
    assert again.checksums == child.checksums and again.sample_id == child.sample_id
