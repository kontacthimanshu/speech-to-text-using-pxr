"""T077 - deterministic plan expansion, item keys, capability-aware variation."""

from __future__ import annotations

import hashlib
import tomllib
from pathlib import Path

from pare.corpus.manifest import load_manifest, manifest_from_dict
from pare.corpus.planner import plan
from pare.provenance.canonical_json import canonical_json

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "configs" / "corpus" / "demo-fake.manifest.toml"


def _small(**variation: object) -> dict:
    raw = tomllib.loads(DEMO.read_text(encoding="utf-8"))
    raw["targets"] = raw["targets"][:2]
    raw["voices"] = [v for v in raw["voices"] if v["voice_id"] in ("fake:alpha", "fake:gamma")]
    raw["variation"].update(variation)
    return raw


def test_order_is_targets_voices_carriers_grid_index() -> None:
    p = plan(manifest_from_dict(_small()))
    keys = [(i.target_id, i.voice_id, i.carrier, i.realization_index) for i in p.items]
    assert keys[0] == ("w-yes", "fake:alpha", "{w}", 0)
    assert keys[1] == ("w-yes", "fake:alpha", "{w}", 1)
    targets = [k[0] for k in keys]
    assert targets == sorted(targets, key=["w-yes", "w-no"].index)
    first_target_voices = [k[1] for k in keys if k[0] == "w-yes"]
    assert first_target_voices == sorted(
        first_target_voices, key=["fake:alpha", "fake:gamma"].index
    )


def test_item_key_is_sha256_of_canonical_request() -> None:
    p = plan(manifest_from_dict(_small()))
    item = p.items[0]
    assert (
        item.request_sha256
        == "sha256:" + hashlib.sha256(canonical_json(item.request.to_dict())).hexdigest()
    )
    body = {
        "target_id": item.target_id,
        "voice_id": item.voice_id,
        "realization_index": item.realization_index,
        "request_sha256": item.request_sha256,
    }
    assert item.item_key == "sha256:" + hashlib.sha256(canonical_json(body)).hexdigest()
    assert len({i.item_key for i in p.items}) == len(p.items)


def test_identical_manifests_identical_plans() -> None:
    a = plan(load_manifest(DEMO))
    b = plan(load_manifest(DEMO))
    assert a.to_dict() == b.to_dict() and a.plan_sha256 == b.plan_sha256


def test_unsupported_controls_recorded_and_not_distinct_skipped() -> None:
    # fake:gamma has no pitch control: a pitch-only grid collapses to one distinct setting
    raw = _small(rate=[1.0], pitch_semitones=[-2, 0, 2], realizations_per_target_voice=3)
    raw["targets"][0]["carriers"] = ["{w}"]
    p = plan(manifest_from_dict(raw))
    alpha = [i for i in p.items if i.voice_id == "fake:alpha" and i.target_id == "w-yes"]
    gamma = [i for i in p.items if i.voice_id == "fake:gamma" and i.target_id == "w-yes"]
    assert len(alpha) == 3 and all(not i.unsupported for i in alpha)
    assert len(gamma) == 1 and gamma[0].unsupported == ("pitch",)
    skipped = [s for s in p.skipped if s["voice_id"] == "fake:gamma" and s["target_id"] == "w-yes"]
    assert len(skipped) == 2 and {s["reason"] for s in skipped} == {"not_distinct"}


def test_expect_unsupported_targets_are_reported_not_planned() -> None:
    p = plan(load_manifest(DEMO))
    assert "pc-unsupported-initial-ng" not in {i.target_id for i in p.items}
    assert [u["target_id"] for u in p.unsupported_contexts] == ["pc-unsupported-initial-ng"]
    assert p.unsupported_contexts[0]["reason"].startswith("expect_unsupported")


def test_carrier_rendering() -> None:
    # carriers vary before the rate/pitch grid; with a single grid point both carriers are used
    p = plan(manifest_from_dict(_small(rate=[1.0])))
    texts = {i.request.text for i in p.items if i.target_id == "w-yes"}
    assert texts == {"yes", "say yes again"}
