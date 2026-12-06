"""T042 - the ``grid_roles`` split policy (data-model §2, research R2-005)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.corpus.freeze import freeze
from pare.corpus.leakage import leakage_audit
from pare.corpus.records import AugmentationLineage
from pare.corpus.registry import CorpusStore
from pare.corpus.splits import SplitPolicy, assign_splits

GRID = {"policy_id": "g", "kind": "grid_roles", "salt": "s", "same_speaker_allowed": True}


def _audio(i: int) -> Any:
    return 0.2 * np.sin(np.arange(8000) / (3 + i))


def _add(store: CorpusStore, make_sample: Any, sid: str, i: int, **settings: Any) -> Any:
    extra = settings.pop("extra", {})
    sample = make_sample(
        sid,
        "yes",
        "g1",
        synthesis_settings={"request": {"text": "yes"}, "engine_args": [], **settings},
        **extra,
    )
    return store.register_audio_sample(sample, _audio(i))


def test_same_speaker_allowed_only_for_grid_roles() -> None:
    SplitPolicy.model_validate(GRID)
    with pytest.raises(ValueError):
        SplitPolicy.model_validate(
            {
                "policy_id": "p",
                "salt": "s",
                "same_speaker_allowed": True,
                "proportions": {"reference": 0.6, "validation": 0.2, "test": 0.2},
            }
        )
    with pytest.raises(ValueError):  # group_hash still needs proportions
        SplitPolicy.model_validate({"policy_id": "p", "salt": "s"})


def test_phase1_policy_hash_is_unchanged() -> None:
    from pare.corpus.splits import load_split_policy

    root = Path(__file__).resolve().parents[2]
    policy = load_split_policy(root / "configs" / "splits" / "phase1.toml")
    dumped = policy.policy_dict()
    assert "kind" not in dumped and "same_speaker_allowed" not in dumped


def test_split_equals_grid_role_and_only_kept_enter(tmp_path: Path, make_sample: Any) -> None:
    store = CorpusStore(tmp_path)
    _add(store, make_sample, "smp_r", 0, grid_role="reference", extra={"selection_status": "kept"})
    _add(store, make_sample, "smp_v", 1, grid_role="validation", extra={"selection_status": "kept"})
    _add(store, make_sample, "smp_t", 2, grid_role="test", extra={"selection_status": "kept"})
    _add(
        store, make_sample, "smp_s", 3, grid_role="test", extra={"selection_status": "spare_unused"}
    )
    _add(store, make_sample, "smp_n", 4)  # no grid role
    _add(store, make_sample, "smp_u", 5, grid_role="test")  # synthetic, never selected
    split = assign_splits(store, SplitPolicy.model_validate(GRID))
    assert {r: [e["sample_id"] for e in v] for r, v in split.roles.items()} == {
        "reference": ["smp_r"],
        "validation": ["smp_v"],
        "test": ["smp_t"],
    }
    assert {e["sample_id"]: e["reason"] for e in split.excluded} == {
        "smp_s": "spare_unused",
        "smp_n": "no_grid_role",
        "smp_u": "not_selected",
    }
    assert store.get_sample("smp_t").split == "test"


def test_human_and_noise_samples_use_their_declared_role(tmp_path: Path, make_sample: Any) -> None:
    store = CorpusStore(tmp_path)
    _add(
        store,
        make_sample,
        "smp_h",
        0,
        grid_role="test",
        take=4,
        extra={"source_type": "human", "provider": "human"},
    )
    split = assign_splits(store, SplitPolicy.model_validate(GRID))
    assert [e["sample_id"] for e in split.roles["test"]] == ["smp_h"]


def test_augmented_children_inherit_the_parent_role(tmp_path: Path, make_sample: Any) -> None:
    store = CorpusStore(tmp_path)
    parent = _add(
        store, make_sample, "smp_p", 0, grid_role="test", extra={"selection_status": "kept"}
    )
    child = make_sample(
        "smp_c",
        "yes",
        "g1",
        source_type="augmented",
        augmentation_lineage=AugmentationLineage(
            parent_sample_id="smp_p", family_id=parent.augmentation_lineage.family_id, ops=[]
        ),
    )
    store.register_audio_sample(child, _audio(9) * 0.5)
    split = assign_splits(store, SplitPolicy.model_validate(GRID))
    assert sorted(e["sample_id"] for e in split.roles["test"]) == ["smp_c", "smp_p"]


def test_speaker_overlap_allowed_but_recording_and_family_leakage_detected(
    tmp_path: Path, make_sample: Any
) -> None:
    store = CorpusStore(tmp_path)
    a = _add(
        store, make_sample, "smp_a", 0, grid_role="reference", extra={"selection_status": "kept"}
    )
    b = _add(store, make_sample, "smp_b", 1, grid_role="test", extra={"selection_status": "kept"})
    # a shared recording and a shared duplicate family across roles must be reported
    store.put_sample(
        b.model_copy(update={"recording_id": a.recording_id, "duplicate_family_id": "dup_x"})
    )
    store.put_sample(a.model_copy(update={"duplicate_family_id": "dup_x"}))
    frozen = freeze(assign_splits(store, SplitPolicy.model_validate(GRID)))
    audit = leakage_audit(frozen, store)
    assert audit.checks["speaker"]["status"] == "pass" and audit.checks["speaker"]["allowed"]
    assert audit.checks["recording"]["status"] == "fail"
    assert audit.checks["duplicate"]["status"] == "fail"
    assert not audit.passed
