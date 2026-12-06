"""T047 - held-out voices (FR-224): fixed role, never reference, excluded from dictionaries."""

from __future__ import annotations

from pathlib import Path

import pytest

from pare.corpus.voices import VoiceProfile, load_voices
from pare.errors import ConfigError

ROOT = Path(__file__).resolve().parents[2]


def test_fixed_role_must_be_validation_or_test() -> None:
    base = load_voices()["fake:alpha"]
    assert base.fixed_role is None
    VoiceProfile.model_validate({**base.model_dump(), "fixed_role": "test"})
    with pytest.raises(ValueError):
        VoiceProfile.model_validate({**base.model_dump(), "fixed_role": "reference"})


def test_fixed_role_voice_only_produces_its_role(tmp_path: Path) -> None:
    from pare.corpus.manifest import manifest_from_dict
    from pare.corpus.planner import plan

    voices = dict(load_voices())
    voices["fake:val"] = voices["fake:alpha"].model_copy(
        update={"voice_id": "fake:val", "identity_group": "fake-val", "fixed_role": "validation"}
    )
    raw = {
        "schema_version": 1,
        "manifest_id": "t",
        "manifest_version": "1",
        "language": "en-US",
        "budget": {"max_requests": 100},
        "voices": [{"voice_id": "fake:val", "identity_group": "fake-val"}],
        "targets": [{"target_id": "w-yes", "kind": "word", "text": "yes"}],
        "variation": {
            "grid": [
                {"role": "reference", "rate": 1.0},
                {"role": "validation", "rate": 1.1},
                {"role": "test", "rate": 0.9},
            ]
        },
    }
    p = plan(manifest_from_dict(raw, voices=voices), voices)
    assert [i.grid_role for i in p.items] == ["validation"]
    assert p.items[0].fixed_role == "validation"


def test_fixed_role_voice_without_grid_is_refused() -> None:
    from pare.corpus.manifest import manifest_from_dict
    from pare.corpus.planner import plan

    voices = dict(load_voices())
    voices["fake:val"] = voices["fake:alpha"].model_copy(
        update={"voice_id": "fake:val", "identity_group": "fake-val", "fixed_role": "validation"}
    )
    raw = {
        "schema_version": 1,
        "manifest_id": "t",
        "manifest_version": "1",
        "language": "en-US",
        "budget": {"max_requests": 100},
        "voices": [{"voice_id": "fake:val", "identity_group": "fake-val"}],
        "targets": [{"target_id": "w-yes", "kind": "word", "text": "yes"}],
    }
    with pytest.raises(ConfigError):
        plan(manifest_from_dict(raw, voices=voices), voices)


def test_dictionary_build_excludes_fixed_role_voices(recognition_fixture_dictionary) -> None:  # type: ignore[no-untyped-def]
    voices = {e.voice_id for e in recognition_fixture_dictionary.templates}
    assert "fixture:unseen" not in voices


@pytest.mark.skipif(
    not (ROOT / "configs" / "voices" / "piper.toml")
    .read_text(encoding="utf-8")
    .count("fixed_role"),
    reason="Phase 2 voice profiles are written in T056",
)
def test_phase2_voice_set_has_disjoint_heldout_identities() -> None:
    voices = load_voices()
    held = {v.identity_group: v.fixed_role for v in voices.values() if v.fixed_role}
    assert sum(r == "validation" for r in held.values()) >= 2
    assert sum(r == "test" for r in held.values()) >= 2
    reference = {v.identity_group for v in voices.values() if not v.fixed_role}
    assert not set(held) & reference
