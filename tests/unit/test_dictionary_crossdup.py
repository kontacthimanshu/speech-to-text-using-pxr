"""T045 - cross-word near-duplicate check: relative threshold, prefilter, report (data-model §3)."""

from __future__ import annotations

from typing import Any

import numpy as np

from pare.dictionary.crossdup import check_cross_duplicates
from pare.features import REFERENCE_CONFIG
from pare.matching.dtw import dtw_distance
from pare.matching.frontend import DEFAULT_FRONTEND, prepare_db
from pare.quantize import from_gray

CFG = REFERENCE_CONFIG


def _gray(seed: int, centre: int, frames: int = 40) -> Any:
    """A 'word': a band of energy around ``centre`` with seeded jitter, padded by silence."""
    rng = np.random.default_rng(seed)
    gray = np.zeros((80, frames + 20), dtype=np.uint8)
    for t in range(10, 10 + frames):
        lo = max(0, centre - 6 + int(rng.integers(-2, 3)))
        gray[:, t] = 150 + rng.integers(0, 10, size=80)
        gray[lo : lo + 12, t] = 210 + rng.integers(0, 40, size=12)
    return gray


def _features(gray: Any) -> Any:
    hop = CFG.hop_length / CFG.sample_rate_hz
    return prepare_db(from_gray(gray, CFG.quantization), DEFAULT_FRONTEND, frame_hop_s=hop).features


def _items() -> list[tuple[str, str, Any]]:
    out = []
    for word, centre in (("alpha", 20), ("beta", 55)):
        for k in range(5):
            out.append((f"{word}/v/{k}", word, _gray(100 * centre + k, centre)))
    return sorted(out)


def test_threshold_is_half_the_first_percentile_of_same_word_distances() -> None:
    items = _items()
    report = check_cross_duplicates(items, CFG)
    same = []
    for i, (_, wa, ga) in enumerate(items):
        for _, wb, gb in items[i + 1 :]:
            if wa == wb:
                got = dtw_distance(_features(ga), _features(gb))
                assert got is not None
                same.append(got[1])
    assert report.n_same_word_pairs == len(same) == 2 * 10
    assert report.q == float(np.quantile(same, 0.01))
    assert report.threshold == 0.5 * report.q
    assert report.duplicates == []


def test_a_mislabelled_copy_is_found() -> None:
    items = _items()
    alpha0 = next(g for tid, _, g in items if tid == "alpha/v/0")
    items = sorted([*items, ("beta/v/copy", "beta", alpha0.copy())])
    report = check_cross_duplicates(items, CFG)
    assert [(d["a"], d["b"]) for d in report.duplicates] == [("alpha/v/0", "beta/v/copy")]
    assert report.duplicates[0]["distance_norm"] < 1e-5  # identical audio (float residue)
    assert report.n_candidates >= 1


def test_report_records_rule_parameters() -> None:
    doc = check_cross_duplicates(_items(), CFG).to_dict()
    assert doc["quantile"] == 0.01 and doc["dup_ratio"] == 0.5
    assert {"q", "threshold", "prefilter_bound", "n_candidates", "duplicates"} <= set(doc)


def test_genuine_confusable_fixture_pairs_are_not_refused(
    recognition_fixture_dictionary: Any,
) -> None:
    d = recognition_fixture_dictionary
    items = sorted((t.template_id, t.word_id, d.matrix(t.template_id)) for t in d.templates)
    report = check_cross_duplicates(items, CFG)
    assert report.duplicates == []
    assert report.q is not None and report.q > 0
