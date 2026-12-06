"""SC-074 (Phase 2 extension): the accepted recognition baseline and the 10% regression rule.

A baseline only counts with a named approver; without one the regression metric is BLOCKED (never
silently passed); with one it is the measured p95 over the accepted p95."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pare.evaluation.collectors import environment
from pare.evaluation.collectors.environment import load_recognition_baseline, recognition_extension


def _write(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    return path


def test_no_file_or_no_approver_means_no_baseline(tmp_path: Path) -> None:
    assert load_recognition_baseline(tmp_path / "missing.toml") is None
    unsigned = _write(
        tmp_path / "a.toml", '[recognition_baseline]\napproved_by = ""\nlatency_ms_p95 = 50.0\n'
    )
    assert load_recognition_baseline(unsigned) is None
    no_value = _write(tmp_path / "b.toml", '[recognition_baseline]\napproved_by = "owner"\n')
    assert load_recognition_baseline(no_value) is None


def test_an_approved_baseline_is_read(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "c.toml",
        '[recognition_baseline]\napproved_by = "Claude, under owner delegation"\n'
        "latency_ms_p95 = 1234.5\n",
    )
    assert load_recognition_baseline(path) == 1234.5


def _ctx() -> Any:
    from types import SimpleNamespace

    return SimpleNamespace()


def test_unavailable_benchmark_blocks(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from pare.evaluation.collectors import recognition_latency

    monkeypatch.setattr(recognition_latency, "bench", lambda ctx: None)
    metric, info = recognition_extension(_ctx(), tmp_path / "none.toml")
    assert metric.status == "blocked" and info == {}


def test_regression_ratio_blocked_without_baseline_and_measured_with_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from pare.evaluation.collectors import recognition_latency

    monkeypatch.setattr(
        recognition_latency, "bench", lambda ctx: {"summary": {"latency_ms_p95": 110.0}}
    )
    metric, info = recognition_extension(_ctx(), tmp_path / "none.toml")
    assert metric.observed is True
    assert info["regression_ratio"].status == "blocked"
    baseline = _write(
        tmp_path / "ok.toml",
        '[recognition_baseline]\napproved_by = "owner"\nlatency_ms_p95 = 100.0\n',
    )
    metric, info = recognition_extension(_ctx(), baseline)
    assert info["accepted_p95"] == 100.0
    assert info["regression_ratio"].observed == pytest.approx(1.1)
    assert environment.NAME == "environment"
