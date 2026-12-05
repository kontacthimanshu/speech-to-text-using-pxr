"""T087 - freezing, immutability, leakage audit and the compromised state."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.corpus.freeze import freeze, load_frozen, mark_compromised, store_frozen
from pare.corpus.leakage import leakage_audit
from pare.corpus.registry import CorpusStore
from pare.corpus.splits import SplitPolicy, assign_splits
from pare.errors import CorpusRefused

POLICY = SplitPolicy.model_validate(
    {
        "policy_id": "t",
        "group_key": "source_identity",
        "salt": "audit",
        "proportions": {"reference": 0.5, "validation": 0.25, "test": 0.25},
        "intentional_overlap": {"speaker": False},
    }
)


def _store(tmp_path: Path, make_sample: Any) -> CorpusStore:
    store = CorpusStore(tmp_path / "data")
    x = 0.2 * np.sin(np.arange(8000) / 9)
    for i in range(24):
        store.register_audio_sample(make_sample(f"smp_{i:03d}", "yes", f"g{i}"), x * (1 + i / 40))
    return store


def test_freeze_is_canonical_and_immutable(tmp_path: Path, make_sample: Any) -> None:
    store = _store(tmp_path, make_sample)
    split = assign_splits(store, POLICY, split_id="sp")
    frozen = freeze(split)
    assert frozen.frozen_sha256.startswith("sha256:")
    assert freeze(split).frozen_sha256 == frozen.frozen_sha256
    store_frozen(frozen, store)
    assert load_frozen("sp", store).frozen_sha256 == frozen.frozen_sha256
    assert store.get_split("sp").status == "frozen"
    with pytest.raises(CorpusRefused) as info:
        assign_splits(store, POLICY, split_id="sp")
    assert info.value.code == "E-SPLIT-FROZEN"
    path = store.frozen_path("sp")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["roles"]["test"] = []
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(CorpusRefused) as info2:
        load_frozen("sp", store)
    assert info2.value.code == "E-SPLIT-HASH"


def test_clean_split_passes_audit(tmp_path: Path, make_sample: Any) -> None:
    store = _store(tmp_path, make_sample)
    frozen = freeze(assign_splits(store, POLICY, split_id="sp"))
    audit = leakage_audit(frozen, store)
    assert audit.passed
    assert set(audit.checks) == {"recording", "family", "speaker", "duplicate", "text_template"}
    assert all(c["status"] == "pass" for c in audit.checks.values())


def test_injected_overlaps_fail_with_counts(tmp_path: Path, make_sample: Any) -> None:
    store = _store(tmp_path, make_sample)
    split = assign_splits(store, POLICY, split_id="sp")
    ref = [e["sample_id"] for e in split.roles["reference"]]
    test = [e["sample_id"] for e in split.roles["test"]]
    assert ref and test
    a, b = store.get_sample(ref[0]), store.get_sample(test[0])
    # recording + family + speaker + duplicate + sentence-text overlap between ref and test
    store.put_sample(
        b.model_copy(
            update={
                "recording_id": a.recording_id,
                "identity_group": a.identity_group,
                "duplicate_family_id": "dup_x",
                "augmentation_lineage": a.augmentation_lineage,
                "target_kind": "sentence",
                "normalized_text": "the young ship sang",
            }
        )
    )
    store.put_sample(
        a.model_copy(
            update={
                "duplicate_family_id": "dup_x",
                "target_kind": "sentence",
                "normalized_text": "the young ship sang",
            }
        )
    )
    audit = leakage_audit(freeze(split), store)
    assert not audit.passed
    for check in ("recording", "family", "speaker", "duplicate", "text_template"):
        assert audit.checks[check]["status"] == "fail", check
        assert audit.checks[check]["count"] >= 1


def test_compromised_is_terminal(tmp_path: Path, make_sample: Any) -> None:
    store = _store(tmp_path, make_sample)
    frozen = freeze(assign_splits(store, POLICY, split_id="sp"))
    store_frozen(frozen, store)
    mark_compromised("sp", store, reason="test labels leaked into tuning")
    split = store.get_split("sp")
    assert split.status == "compromised"
    assert [h["status"] for h in split.history] == ["draft", "frozen", "compromised"]
    assert load_frozen("sp", store).frozen_sha256 == frozen.frozen_sha256  # results retained
    with pytest.raises(CorpusRefused):
        mark_compromised("sp", store, reason="again")
    with pytest.raises(CorpusRefused):
        assign_splits(store, POLICY, split_id="sp")  # a new split id is required
    assign_splits(store, POLICY, split_id="sp-v2")
