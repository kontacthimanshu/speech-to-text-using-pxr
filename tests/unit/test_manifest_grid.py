"""T040 - realisation grid with roles and spare cells (data-model §2, research R2-005)."""

from __future__ import annotations

import tomllib
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.audio.encode import pcm16_wav_bytes
from pare.corpus.dedupe import select_cells
from pare.corpus.manifest import GridCell, load_manifest, manifest_from_dict
from pare.corpus.planner import plan
from pare.corpus.records import AugmentationLineage, CorpusSample
from pare.corpus.registry import CorpusStore
from pare.corpus.voices import VoiceProfile, load_voices

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "configs" / "corpus" / "demo-fake.manifest.toml"

GRID = [
    {"role": "reference", "rate": 1.0, "text_form": "{w}."},
    {"role": "reference", "rate": 1.1, "text_form": "{w}."},
    {"role": "reference", "rate": 0.9, "text_form": "{w}.", "spare": True},
    {"role": "validation", "rate": 1.0, "text_form": "{w}!"},
    {"role": "validation", "rate": 1.2, "text_form": "{w}!", "spare": True},
    {"role": "test", "rate": 0.95, "noise_scale": 0.5, "text_form": "{w}."},
    {"role": "test", "rate": 1.05, "noise_scale": 0.5, "text_form": "{w}.", "spare": True},
    {"role": "validation", "rate": 0.8, "text_form": "{w}!", "voices": "heldout"},
    {"role": "test", "rate": 1.3, "text_form": "{w}.", "voices": "heldout"},
]


def _voices() -> dict[str, VoiceProfile]:
    voices = dict(load_voices())
    base = voices["fake:alpha"]
    voices["fake:held-test"] = base.model_copy(
        update={"voice_id": "fake:held-test", "identity_group": "fake-held", "fixed_role": "test"}
    )
    return voices


def _manifest(grid: list[dict[str, Any]] | None = GRID, **variation: Any) -> Any:
    raw = tomllib.loads(DEMO.read_text(encoding="utf-8"))
    raw["targets"] = raw["targets"][:2]
    raw["voices"] = [{"voice_id": "fake:alpha", "identity_group": "fake-alpha"}]
    if grid is not None:  # a held-out voice needs a role grid
        raw["voices"].append({"voice_id": "fake:held-test", "identity_group": "fake-held"})
    raw["variation"] = {"realizations_per_target_voice": 50, **variation}
    if grid is not None:
        raw["variation"]["grid"] = grid
    return manifest_from_dict(raw, voices=_voices())


def test_grid_cell_fields_and_defaults() -> None:
    cell = GridCell(role="test")
    assert (cell.rate, cell.pitch_semitones, cell.noise_scale, cell.text_form) == (
        1.0,
        0.0,
        None,
        "{w}",
    )
    assert cell.spare is False and cell.voices == "all"
    with pytest.raises(ValueError):
        GridCell(role="test", text_form="no placeholder")


def test_grid_overrides_the_cartesian_product() -> None:
    p = plan(_manifest(), _voices())
    alpha = [
        i for i in p.items if i.voice_id == "fake:alpha" and i.target_id == p.items[0].target_id
    ]
    assert [i.grid_role for i in alpha] == [
        "reference",
        "reference",
        "reference",
        "validation",
        "validation",
        "test",
        "test",
    ]
    assert [i.spare for i in alpha] == [False, False, True, False, True, False, True]
    assert alpha[0].request.text.endswith(".") and alpha[3].request.text.endswith("!")
    assert alpha[5].request.noise_scale == 0.5 and alpha[0].request.noise_scale is None
    assert [i.realization_index for i in alpha] == list(range(7))
    assert {i.required for i in alpha if i.grid_role == "reference"} == {2}


def test_fixed_role_voice_uses_only_its_role_and_heldout_cells() -> None:
    p = plan(_manifest(), _voices())
    held = [i for i in p.items if i.voice_id == "fake:held-test"]
    assert {i.grid_role for i in held} == {"test"}
    per_target = Counter(i.target_id for i in held)
    # enrolled test cells (2, one spare) + the held-out test cell = 3 per target
    assert set(per_target.values()) == {3}
    assert {i.required for i in held} == {2}


def test_role_is_part_of_the_item_key() -> None:
    grid = [
        {"role": "reference", "rate": 1.0, "text_form": "{w}."},
        {"role": "test", "rate": 1.0, "text_form": "{w}."},
    ]
    p = plan(_manifest(grid), _voices())
    alpha = [i for i in p.items if i.voice_id == "fake:alpha"][:2]
    same = [{**i.request.to_dict(), "seed": None} for i in alpha]
    assert same[0] == same[1]  # identical settings apart from the per-cell seed
    assert (alpha[0].grid_role, alpha[1].grid_role) == ("reference", "test")
    assert alpha[0].item_key != alpha[1].item_key


def test_noise_scale_and_text_forms_without_grid() -> None:
    p = plan(_manifest(None, text_forms=["{w}.", "{w}?"], noise_scale=[0.5, 0.8]), _voices())
    alpha = [
        i for i in p.items if i.voice_id == "fake:alpha" and i.target_id == p.items[0].target_id
    ]
    texts = {(i.request.text[-1], i.request.noise_scale) for i in alpha if i.carrier == "{w}"}
    assert texts == {(".", 0.5), (".", 0.8), ("?", 0.5), ("?", 0.8)}
    assert all(i.grid_role is None for i in alpha)


def _sample(
    store: CorpusStore, i: int, role: str, index: int, required: int, pcm_seed: int
) -> CorpusSample:
    rng = np.random.default_rng(pcm_seed)
    wav = pcm16_wav_bytes(rng.normal(scale=0.1, size=8000), 16000)
    sample = CorpusSample.model_validate(
        {
            "sample_id": f"smp_{i:04d}",
            "recording_id": f"rec_{i:04d}",
            "intended_text": "yes.",
            "normalized_text": "yes",
            "voice_id": "fake:alpha",
            "identity_group": "fake-alpha",
            "provider": "fake",
            "provider_model": "m",
            "provider_version": "1",
            "synthesis_settings": {
                "grid_role": role,
                "grid_required": required,
                "realization_index": index,
            },
            "source_type": "synthetic",
            "language": "en-US",
            "accent": "en-US",
            "augmentation_lineage": AugmentationLineage(family_id=f"fam_{i}"),
            "audio_params": {},
            "checksums": {"wav": "sha256:" + "0" * 64, "pcm16": "sha256:" + "0" * 64},
            "rights_ref": "rights_fake_tones",
            "target_id": "w-yes",
            "target_kind": "word",
        }
    )
    return store.register_audio(sample, wav)


def test_spare_selection_keeps_first_n_unique_in_grid_order(tmp_path: Path) -> None:
    store = CorpusStore(tmp_path)
    # reference cells: index 0, 1 (dup of 0), 2, 3 (spare) ; N = 2
    made = [
        _sample(store, 0, "reference", 0, 2, 1),
        _sample(store, 1, "reference", 1, 2, 1),  # identical audio -> duplicate of 0
        _sample(store, 2, "reference", 2, 2, 2),
        _sample(store, 3, "reference", 3, 2, 3),
        _sample(store, 4, "test", 4, 2, 4),  # only 1 unique test sample: deficient
    ]
    from pare.corpus.dedupe import find_duplicates

    find_duplicates(store)
    report = select_cells(store)
    status = {s.sample_id: s.selection_status for s in store.samples()}
    assert status == {
        made[0].sample_id: "kept",
        made[1].sample_id: "duplicate",
        made[2].sample_id: "kept",
        made[3].sample_id: "spare_unused",
        made[4].sample_id: "kept",
    }
    assert report.deficiencies == [
        {"voice_id": "fake:alpha", "word_id": "yes", "role": "test", "required": 2, "kept": 1}
    ]
    assert report.counts["kept"] == 3


def test_duplicate_family_across_roles_keeps_only_its_first_member(tmp_path: Path) -> None:
    """data-model §2: members of a duplicate family other than its first (in declared grid
    order) are ``duplicate`` wherever they are, so no family crosses roles and a spare of the
    later role takes the place (found by the Phase 2 leakage audit: 108 crossing families)."""
    store = CorpusStore(tmp_path)
    made = [
        _sample(store, 0, "reference", 0, 1, 1),
        _sample(store, 1, "reference", 1, 1, 2),  # reference spare
        _sample(store, 2, "test", 2, 1, 1),  # identical to the reference sample 0
        _sample(store, 3, "test", 3, 1, 3),  # test spare fills the cell
    ]
    from pare.corpus.dedupe import find_duplicates

    find_duplicates(store)
    report = select_cells(store)
    status = {s.sample_id: s.selection_status for s in store.samples()}
    assert status == {
        made[0].sample_id: "kept",
        made[1].sample_id: "spare_unused",
        made[2].sample_id: "duplicate",
        made[3].sample_id: "kept",
    }
    assert report.deficiencies == []


@pytest.mark.skipif(
    not (ROOT / "configs" / "corpus" / "phase2-words.manifest.toml").exists(),
    reason="the Phase 2 manifest is written in T057",
)
def test_phase2_words_plan_meets_fr012_fr203_fr224() -> None:
    manifest = load_manifest(ROOT / "configs" / "corpus" / "phase2-words.manifest.toml")
    voices = load_voices()
    p = plan(manifest, voices)
    ref = [i for i in p.items if i.grid_role == "reference" and not i.spare]
    assert len(ref) >= 5000
    ref_identities = {voices[i.voice_id].identity_group for i in ref}
    assert len(ref_identities) >= 10
    assert len({voices[i.voice_id].provider for i in ref}) >= 2
    by_model = Counter(voices[v].base_model_id for v in {i.voice_id for i in ref})
    assert max(by_model.values()) <= len(ref_identities) / 2
    fixed = {
        v.identity_group: v.fixed_role
        for v in (voices[i.voice_id] for i in p.items)
        if v.fixed_role
    }
    assert sum(r == "validation" for r in fixed.values()) >= 2
    assert sum(r == "test" for r in fixed.values()) >= 2
    assert not set(fixed) & ref_identities
    words = {i.target_id for i in ref}
    assert len(words) == 50


def test_espeak_extension_adds_only_pitch_shifted_espeak_cells() -> None:
    """The eSpeak NG extension (FR-203/FR-204): same roles and kept counts as the shared grid, one
    voice, and a pitch offset on every cell, which the shared grid never uses (pitch 0)."""
    voices = load_voices()
    shared = plan(load_manifest(ROOT / "configs" / "corpus" / "phase2-words.manifest.toml"), voices)
    ext = plan(
        load_manifest(ROOT / "configs" / "corpus" / "phase2-words-espeak.manifest.toml"), voices
    )
    assert {i.voice_id for i in ext.items} == {"espeak-ng:en-us"}
    assert all(i.request.pitch_semitones != 0.0 for i in ext.items)
    assert all(i.request.pitch_semitones == 0.0 for i in shared.items)
    kept = Counter((i.grid_role, i.required) for i in ext.items if not i.spare)
    assert kept == {("reference", 10): 500, ("validation", 2): 100, ("test", 3): 150}
    assert len({i.request_sha256 for i in ext.items}) == len(ext.items) == 950
    assert not {i.request_sha256 for i in ext.items} & {i.request_sha256 for i in shared.items}
