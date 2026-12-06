"""T073 - ``pare bench recognise``: declared workload, warm-up, fresh process, p50/p95 and RSS."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from pare.bench.runner import RECOGNISE_INPUTS, recognise_inputs

ROOT = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.perf


def test_declared_workload_is_stable() -> None:
    first = recognise_inputs(ROOT)
    assert len(first) == RECOGNISE_INPUTS
    assert first == recognise_inputs(ROOT)
    assert all(p.suffix == ".wav" and p.is_file() for p in first)


def test_bench_recognise_in_a_fresh_process(tmp_path: Path) -> None:
    done = subprocess.run(
        [
            sys.executable,
            "-m",
            "pare",
            "--json",
            "bench",
            "recognise",
            "--repeat",
            "2",
            "--out-dir",
            str(tmp_path),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    doc = json.loads(done.stdout)
    w = doc["workload"]
    assert w["warmup"] == 1 and w["repeat"] == 2
    assert w["inputs"] == [p.name for p in recognise_inputs(ROOT)]
    assert doc["runs"] == 2 * RECOGNISE_INPUTS
    s = doc["summary"]
    assert 0 < s["latency_ms_p50"] <= s["latency_ms_p95"]
    assert s["peak_rss_bytes"] > 0
    assert (tmp_path / "bench-recognise.json").is_file()
    assert all(p["top_word"] for p in doc["per_input"])


def test_missing_declared_workload_is_a_refusal_not_a_crash(tmp_path: Path) -> None:
    """Outside the repository (e.g. behind ``--config elsewhere/pare.toml``) the committed
    workload is absent: exit 4 with E-ARGS naming ``--inputs``, never an internal error."""
    from pare.errors import ConfigError

    with pytest.raises(ConfigError) as err:
        recognise_inputs(tmp_path)
    assert err.value.code == "E-ARGS" and "--inputs" in str(err.value)
