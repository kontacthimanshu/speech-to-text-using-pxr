"""T091 - corpus smoke: generate (cache-only) -> import -> dedupe -> validate -> split -> freeze ->
audit -> convert every accepted sample to PXR with lineage back to its sample record."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pare.corpus import (
    Budget,
    CachedProvider,
    CorpusStore,
    FakeProvider,
    assign_splits,
    find_duplicates,
    freeze,
    generate,
    import_samples,
    leakage_audit,
    plan,
)
from pare.corpus.freeze import store_frozen
from pare.corpus.rights import load_rights
from pare.corpus.splits import load_split_policy
from pare.pipeline import convert

ROOT = Path(__file__).resolve().parents[2]
SMOKE_FIXTURE = ROOT / "fixtures" / "speech-smoke"


def _pipeline(
    store: CorpusStore, p: Any, cache: Path, tmp_path: Path, make_config: Any, human_src: Path
) -> dict[str, Any]:
    run = generate(
        p, CachedProvider(cache), store, budget=Budget(max_requests=10_000), cache_root=cache
    )
    assert run.status == "completed"
    rights = load_rights(ROOT / "configs" / "rights" / "speech-commands.toml")
    assert import_samples(human_src, rights, store).imported > 0
    find_duplicates(store, threshold_db=1.0)
    split = assign_splits(
        store, load_split_policy(ROOT / "configs" / "splits" / "phase1.toml"), split_id="smoke-sp"
    )
    frozen = freeze(split)
    store_frozen(frozen, store)
    audit = leakage_audit(frozen, store)
    assert audit.passed, audit.checks
    accepted = [s for s in store.samples() if s.quality_disposition == "accepted"]
    cfg = make_config()
    out = tmp_path / "pxr"
    for sample in accepted:
        rec = convert(store.audio_path(sample.checksums["wav"]), out / sample.sample_id, cfg)
        lineage = json.loads(Path(rec.sidecar_path).read_text(encoding="utf-8"))["lineage"]
        assert lineage["wav_sha256"] == sample.checksums["wav"]
        assert lineage["recording_id"] == sample.recording_id
    return {"accepted": accepted, "audit": audit}


def test_smoke_flow_with_test_double_cache(
    tmp_path: Path, small_manifest: Any, make_config: Any, make_speech_commands: Any
) -> None:
    """Full flow on a FakeProvider cache (test doubles; never formal evidence)."""
    p = plan(small_manifest)
    cache = tmp_path / "cache"
    seeded = generate(
        p,
        FakeProvider(),
        CorpusStore(tmp_path / "seed"),
        budget=Budget(max_requests=10_000),
        cache_root=cache,
    )
    assert seeded.status == "completed"
    human = make_speech_commands(
        tmp_path / "sc",
        {"yes": ["0a7c2a8d", "1b2c3d4e", "4e5f6071"], "no": ["2c3d4e5f", "3d4e5f60"]},
    )
    result = _pipeline(CorpusStore(tmp_path / "data"), p, cache, tmp_path, make_config, human)
    accepted = result["accepted"]
    assert len({s.identity_group for s in accepted if s.source_type == "synthetic"}) >= 4
    assert {s.source_type for s in accepted} >= {"synthetic", "human", "augmented"}


def test_committed_smoke_corpus(tmp_path: Path, make_config: Any) -> None:
    """The committed Piper + eSpeak NG cache (T110): >= 2 engines and >= 4 voice identities."""
    records = sorted((SMOKE_FIXTURE / "samples").glob("*.json")) if SMOKE_FIXTURE.is_dir() else []
    if not records:
        pytest.skip(
            "BLOCKED: fixtures/speech-smoke not generated yet (T110 needs Piper and "
            "eSpeak NG installed locally)"
        )
    samples = [json.loads(p.read_text(encoding="utf-8")) for p in records]
    engines = {s["provider"] for s in samples if s["source_type"] == "synthetic"}
    assert {"piper", "espeak-ng"} <= engines
    assert len({s["identity_group"] for s in samples if s["source_type"] == "synthetic"}) >= 4
