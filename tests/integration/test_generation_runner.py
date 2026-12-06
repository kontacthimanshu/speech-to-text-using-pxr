"""T079 - generation runner: budget, rate, retry/backoff, quota, cancel, resume, concurrency."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import pytest

from pare.corpus import Budget, CorpusStore, FakeProvider, generate, plan
from pare.corpus.manifest import manifest_from_dict
from pare.corpus.runner import Execution, load_run
from pare.pipeline import CancelToken


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0
        self.sleeps: list[float] = []
        self._lock = threading.Lock()

    def now(self) -> float:
        with self._lock:
            return self.t

    def sleep(self, seconds: float) -> None:
        with self._lock:
            self.sleeps.append(seconds)
            self.t += max(0.0, seconds)


def _plan(raw_factory: Any, **execution: Any) -> Any:
    raw = raw_factory()
    raw["execution"].update(execution)
    return plan(manifest_from_dict(raw))


def test_budget_never_exceeded_across_resumes(tmp_path: Path, small_manifest_raw: Any) -> None:
    p = _plan(small_manifest_raw)
    store = CorpusStore(tmp_path / "data")
    provider = FakeProvider()
    first = generate(
        p,
        provider,
        store,
        budget=Budget(max_requests=5),
        clock=FakeClock(),
        cache_root=tmp_path / "cache",
    )
    assert first.status == "budget_exhausted" and first.exit_code == 6
    assert first.budget_used == 5 and len(provider.calls) == 5
    second = generate(
        p,
        provider,
        store,
        budget=Budget(max_requests=7),
        clock=FakeClock(),
        resume_run_id=first.run_id,
        cache_root=tmp_path / "cache",
    )
    assert second.run_id == first.run_id
    assert second.budget_used == 7 and len(provider.calls) == 7  # ceiling counts across resumes
    third = generate(
        p,
        provider,
        store,
        budget=Budget(max_requests=500),
        clock=FakeClock(),
        resume_run_id=first.run_id,
        cache_root=tmp_path / "cache",
    )
    assert third.status == "completed"
    assert len(provider.calls) == len(p.items)  # accepted items never re-requested


def test_rate_limit_token_bucket(tmp_path: Path, small_manifest_raw: Any) -> None:
    clock = FakeClock()
    p = _plan(small_manifest_raw, max_requests_per_s=4)
    provider = FakeProvider(clock=clock)
    generate(
        p,
        provider,
        CorpusStore(tmp_path / "data"),
        budget=Budget(max_requests=40),
        clock=clock,
        cache_root=tmp_path / "cache",
    )
    times = provider.call_times
    assert len(times) >= 20
    for start in times:
        assert sum(1 for t in times if start <= t < start + 1.0) <= 4


def test_transient_retry_with_backoff(tmp_path: Path, small_manifest_raw: Any) -> None:
    clock = FakeClock()
    p = _plan(small_manifest_raw, max_requests_per_s=1000)
    provider = FakeProvider(faults={"yes": ["transient", "transient"]})
    run = generate(
        p,
        provider,
        CorpusStore(tmp_path / "data"),
        budget=Budget(max_requests=500),
        clock=clock,
        cache_root=tmp_path / "cache",
    )
    first = next(i for i in run.items if i.state == "accepted" and i.attempts == 3)
    assert first.attempts == 3
    backoffs = [s for s in clock.sleeps if s >= 0.5]
    assert len(backoffs) == 2
    assert 1.0 <= backoffs[0] < 1.25 and 2.0 <= backoffs[1] < 2.5  # 1 s, 2 s plus seeded jitter
    again = FakeClock()
    generate(
        p,
        FakeProvider(faults={"yes": ["transient", "transient"]}),
        CorpusStore(tmp_path / "data2"),
        budget=Budget(max_requests=500),
        clock=again,
        cache_root=tmp_path / "cache2",
    )
    assert [s for s in again.sleeps if s >= 0.5] == backoffs  # jitter is seeded


def test_transient_gives_up_after_three_attempts(tmp_path: Path, small_manifest_raw: Any) -> None:
    p = _plan(small_manifest_raw, max_requests_per_s=1000)
    provider = FakeProvider(faults={"yes": ["transient"] * 10})
    run = generate(
        p,
        provider,
        CorpusStore(tmp_path / "data"),
        budget=Budget(max_requests=500),
        clock=FakeClock(),
        cache_root=tmp_path / "cache",
    )
    failed = [i for i in run.items if i.state == "failed_transient"]
    assert failed and all(i.attempts == 3 for i in failed)
    assert run.status == "completed_with_failures"


def test_quota_exhaustion_persists_state(tmp_path: Path, small_manifest_raw: Any) -> None:
    p = _plan(small_manifest_raw, max_requests_per_s=1000)
    store = CorpusStore(tmp_path / "data")
    run = generate(
        p,
        FakeProvider(faults={"no": ["quota"]}),
        store,
        budget=Budget(max_requests=500),
        clock=FakeClock(),
        cache_root=tmp_path / "cache",
    )
    assert run.status == "quota_exhausted" and run.exit_code == 6
    persisted = load_run(store, run.run_id)
    assert persisted.status == "quota_exhausted"
    assert any(i.state == "planned" for i in persisted.items)


def test_cancellation_persists_and_resumes(tmp_path: Path, small_manifest_raw: Any) -> None:
    p = _plan(small_manifest_raw, max_requests_per_s=1000)
    store = CorpusStore(tmp_path / "data")
    token = CancelToken()
    provider = FakeProvider(on_call=lambda n: token.cancel() if n == 3 else None)
    run = generate(
        p,
        provider,
        store,
        budget=Budget(max_requests=500),
        cancel=token,
        clock=FakeClock(),
        cache_root=tmp_path / "cache",
    )
    assert run.status == "cancelled" and run.exit_code == 6
    assert load_run(store, run.run_id).status == "cancelled"
    # a partial file left behind by a crash is deleted on resume
    partial = store.partial_path("sha256:" + "0" * 64)
    partial.parent.mkdir(parents=True, exist_ok=True)
    partial.write_bytes(b"RIFF....")
    resumed = generate(
        p,
        FakeProvider(),
        store,
        budget=Budget(max_requests=500),
        resume_run_id=run.run_id,
        clock=FakeClock(),
        cache_root=tmp_path / "cache",
    )
    assert resumed.status == "completed" and not partial.exists()


def test_resume_replans_unverified_items(tmp_path: Path, small_manifest_raw: Any) -> None:
    p = _plan(small_manifest_raw, max_requests_per_s=1000)
    store = CorpusStore(tmp_path / "data")
    run = generate(
        p,
        FakeProvider(),
        store,
        budget=Budget(max_requests=500),
        clock=FakeClock(),
        cache_root=tmp_path / "cache",
    )
    victim = next(i for i in run.items if i.state == "accepted")
    sample = store.get_sample(victim.sample_id)
    store.audio_path(sample.checksums["wav"]).write_bytes(b"corrupted")
    provider = FakeProvider()
    generate(
        p,
        provider,
        store,
        budget=Budget(max_requests=500),
        resume_run_id=run.run_id,
        clock=FakeClock(),
        cache_root=tmp_path / "cache",
    )
    assert len(provider.calls) == 1  # only the item whose file no longer verifies


def test_concurrency_bound(tmp_path: Path, small_manifest_raw: Any) -> None:
    p = _plan(small_manifest_raw, max_requests_per_s=1000, concurrency=3)
    provider = FakeProvider(delay_s=0.01)
    generate(
        p,
        provider,
        CorpusStore(tmp_path / "data"),
        budget=Budget(max_requests=500),
        concurrency=3,
        cache_root=tmp_path / "cache",
    )
    assert 1 <= provider.max_in_flight <= 3


def test_concurrency_above_eight_refused(tmp_path: Path, small_manifest_raw: Any) -> None:
    from pare.errors import ConfigError

    with pytest.raises(ConfigError):
        generate(
            _plan(small_manifest_raw),
            FakeProvider(),
            CorpusStore(tmp_path / "data"),
            budget=Budget(max_requests=5),
            concurrency=9,
        )


def test_execution_from_manifest() -> None:
    ex = Execution(concurrency=2, timeout_s=30, max_attempts=3, max_requests_per_s=5, seed=1)
    assert ex.backoff_s(1, "k") >= 1.0 and ex.backoff_s(2, "k") >= 2.0
    assert ex.backoff_s(1, "k") == ex.backoff_s(1, "k")
