"""T086 - group-hash split assignment, family inheritance, proportions, intentional overlap."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np

from pare.corpus.records import AugmentationLineage
from pare.corpus.registry import CorpusStore
from pare.corpus.splits import SplitPolicy, assign_splits, load_split_policy, role_for

ROOT = Path(__file__).resolve().parents[2]


def _policy(**kw: Any) -> SplitPolicy:
    base = {
        "policy_id": "t",
        "group_key": "source_identity",
        "salt": "s1",
        "proportions": {"reference": 0.6, "validation": 0.2, "test": 0.2},
        "intentional_overlap": {"speaker": False},
    }
    base.update(kw)
    return SplitPolicy.model_validate(base)


def test_role_is_deterministic_group_hash() -> None:
    policy = _policy()
    key = "synthetic|g1"
    bucket = int(hashlib.sha256(b"s1" + key.encode()).hexdigest(), 16) % 1000
    expected = "reference" if bucket < 600 else "validation" if bucket < 800 else "test"
    assert role_for(key, policy) == expected
    assert load_split_policy(ROOT / "configs" / "splits" / "phase1.toml").salt


def test_groups_and_families_share_a_split(tmp_path: Path, make_sample: Any) -> None:
    store = CorpusStore(tmp_path / "data")
    x = 0.2 * np.sin(np.arange(8000) / 7)
    for i in range(40):
        group = f"g{i % 10}"
        store.register_audio_sample(make_sample(f"smp_{i:03d}", "yes", group), x * (1 + i / 100))
    # an augmented child of smp_000 assigned to a different identity group string must follow it
    parent = store.get_sample("smp_000")
    child = make_sample(
        "smp_child",
        "yes",
        "other-group",
        source_type="augmented",
        augmentation_lineage=AugmentationLineage(
            parent_sample_id="smp_000", family_id=parent.augmentation_lineage.family_id, ops=[]
        ),
    )
    store.register_audio_sample(child, x * 0.5)
    # a duplicate-family member in another group follows its family
    dup = store.get_sample("smp_001").model_copy(update={"duplicate_family_id": "dup_1"})
    store.put_sample(dup)
    other = make_sample("smp_dup2", "yes", "lonely", duplicate_family_id="dup_1")
    store.register_audio_sample(other, x * 0.7)
    split = assign_splits(store, _policy(), split_id="sp1")
    role_of = {e["sample_id"]: role for role, entries in split.roles.items() for e in entries}
    for i in range(40):
        assert role_of[f"smp_{i:03d}"] == role_of[f"smp_{i % 10:03d}"]
    assert role_of["smp_child"] == role_of["smp_000"]
    assert role_of["smp_dup2"] == role_of["smp_001"]
    assert split.status == "draft"
    assert store.get_sample("smp_child").split == role_of["smp_child"]


def test_proportions_on_1000_groups() -> None:
    policy = _policy(salt="proportions")
    roles = [role_for(f"synthetic|group-{i}", policy) for i in range(1000)]
    for role, share in (("reference", 0.6), ("validation", 0.2), ("test", 0.2)):
        assert abs(roles.count(role) / 1000 - share) <= 0.1


def test_intentional_speaker_overlap_keeps_recordings_and_families_disjoint(
    tmp_path: Path, make_sample: Any
) -> None:
    store = CorpusStore(tmp_path / "data")
    x = 0.2 * np.sin(np.arange(8000) / 5)
    for i in range(30):
        store.register_audio_sample(
            make_sample(f"smp_{i:03d}", "yes", "one-speaker"), x * (1 + i / 50)
        )
    split = assign_splits(store, _policy(intentional_overlap={"speaker": True}), split_id="sp2")
    used = {role for role, entries in split.roles.items() if entries}
    assert len(used) >= 2  # same speaker in several roles is allowed here
    family_roles: dict[str, set[str]] = {}
    for role, entries in split.roles.items():
        for e in entries:
            fam = store.get_sample(e["sample_id"]).augmentation_lineage.family_id
            family_roles.setdefault(fam, set()).add(role)
    assert all(len(r) == 1 for r in family_roles.values())
