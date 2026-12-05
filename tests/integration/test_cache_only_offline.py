"""T080 - cache-only generation is offline: no live synthesis, no subprocesses, explicit misses."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from pare.corpus import Budget, CachedProvider, CorpusStore, FakeProvider, generate, plan
from pare.corpus.providers import EspeakNgProvider, PiperProvider


def test_cache_only_replays_without_synthesis(
    tmp_path: Path, small_manifest: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    p = plan(small_manifest)
    cache = tmp_path / "cache"
    seeded = generate(
        p,
        FakeProvider(),
        CorpusStore(tmp_path / "seed"),
        budget=Budget(max_requests=500),
        cache_root=cache,
    )
    assert seeded.status == "completed"

    spawned: list[Any] = []
    live: list[Any] = []
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: spawned.append(a))
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: spawned.append(a))
    for cls in (PiperProvider, EspeakNgProvider, FakeProvider):
        monkeypatch.setattr(cls, "synthesize", lambda self, *a, **k: live.append(a))

    store = CorpusStore(tmp_path / "replay")
    run = generate(
        p, CachedProvider(cache), store, budget=Budget(max_requests=500), cache_root=cache
    )
    assert run.status == "completed"
    assert spawned == [] and live == []
    seed_ids = sorted(s.sample_id for s in CorpusStore(tmp_path / "seed").samples())
    assert sorted(s.sample_id for s in store.samples()) == seed_ids
    for sample in store.samples():
        assert sample.provider == "fake"  # the provenance of the cached asset, not "cached"


def test_cache_misses_fail_explicitly(tmp_path: Path, small_manifest: Any) -> None:
    run = generate(
        plan(small_manifest),
        CachedProvider(tmp_path / "empty"),
        CorpusStore(tmp_path / "data"),
        budget=Budget(max_requests=500),
        cache_root=tmp_path / "empty",
    )
    assert run.items and all(i.state == "failed_permanent" for i in run.items)
    assert {i.last_error for i in run.items} == {"E-CACHE-MISS"}
    assert run.status == "completed_with_failures"
