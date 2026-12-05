"""T082 - exact and near-duplicate families; independent counts (FR-012, research R-011)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from pare.corpus.dedupe import find_duplicates, independent_count
from pare.corpus.registry import CorpusStore


def _add(
    store: CorpusStore, sid: str, text: str, group: str, x: np.ndarray, make_sample: Any
) -> None:
    store.register_audio_sample(make_sample(sid, text, group), x)


def test_exact_near_and_text_isolation(tmp_path: Path, make_sample: Any) -> None:
    store = CorpusStore(tmp_path / "data")
    t = np.arange(16000) / 16000
    base = 0.3 * np.sin(2 * np.pi * 300 * t) * np.hanning(16000)
    _add(store, "smp_a", "yes", "g1", base, make_sample)
    _add(store, "smp_b", "yes", "g1", base.copy(), make_sample)  # byte-identical PCM
    _add(store, "smp_c", "yes", "g1", base * 10 ** (0.1 / 20), make_sample)  # +0.1 dB
    _add(store, "smp_d", "yes", "g1", 0.3 * np.sin(2 * np.pi * 1700 * t), make_sample)
    _add(store, "smp_e", "no", "g1", base.copy(), make_sample)  # same audio, different word
    families = find_duplicates(store, threshold_db=1.0)
    by_member = {m: f for f in families for m in f.members}
    assert by_member["smp_a"] is by_member["smp_b"] is by_member["smp_c"]
    assert by_member["smp_a"].tiers == {"exact", "near"}
    assert "smp_d" not in by_member
    assert "smp_e" not in by_member  # different words are never compared
    assert by_member["smp_a"].threshold_db == 1.0
    samples = list(store.samples())
    assert store.get_sample("smp_a").duplicate_family_id == by_member["smp_a"].family_id
    # independent realisations: one per duplicate family plus all singletons
    assert independent_count(samples) == 3
