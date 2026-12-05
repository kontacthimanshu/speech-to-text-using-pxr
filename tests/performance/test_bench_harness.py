"""T117 - bench structure is stable; >10% latency/peak-memory regressions need an approval."""

from __future__ import annotations

from pathlib import Path

import pytest

from pare.bench.runner import (
    Baseline,
    RegressionApproval,
    compare_to_baseline,
    run_bench,
)

ROOT = Path(__file__).resolve().parents[2]
INPUTS = [ROOT / "fixtures" / "signals" / "tone-1000hz-1s.wav"]

pytestmark = pytest.mark.perf


def test_repeated_runs_have_stable_structure(tmp_path: Path) -> None:
    first = run_bench(INPUTS, tmp_path / "a", repeat=2)
    second = run_bench(INPUTS, tmp_path / "b", repeat=2)
    assert first.to_dict().keys() == second.to_dict().keys()
    assert first.summary.keys() == second.summary.keys()
    assert first.runs == second.runs == 2
    assert first.summary["sizes"] == second.summary["sizes"]  # deterministic outputs


def _baseline(latency: float = 100.0, rss: int = 1000) -> Baseline:
    return Baseline(latency_ms_p95=latency, peak_rss_bytes=rss, env_fingerprint_id="sha256:x")


def test_within_ten_percent_passes() -> None:
    result = compare_to_baseline({"latency_ms_p95": 110.0, "peak_rss_bytes": 1100}, _baseline())
    assert result.passed and result.max_ratio == pytest.approx(1.1)


@pytest.mark.parametrize(
    "current",
    [
        {"latency_ms_p95": 111.0, "peak_rss_bytes": 1000},
        {"latency_ms_p95": 50.0, "peak_rss_bytes": 1101},
    ],
)
def test_regression_flagged_without_approval(current: dict[str, float]) -> None:
    result = compare_to_baseline(current, _baseline())
    assert not result.passed and result.regressions


def test_approved_regression_passes() -> None:
    approval = RegressionApproval(
        metric="latency_ms_p95", max_ratio=1.25, reason="new verify step", approved_by="owner"
    )
    current = {"latency_ms_p95": 120.0, "peak_rss_bytes": 1000}
    result = compare_to_baseline(current, _baseline(), approvals=[approval])
    assert result.passed and result.approved == ["latency_ms_p95"]
    unsigned = approval.model_copy(update={"approved_by": ""})
    assert not compare_to_baseline(current, _baseline(), approvals=[unsigned]).passed


def test_no_accepted_baseline_is_unknown() -> None:
    result = compare_to_baseline({"latency_ms_p95": 1.0, "peak_rss_bytes": 1}, None)
    assert result.passed is None and result.reason


def test_warmup_runs_are_not_timed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from pare.bench import runner

    calls: list[Path] = []
    real = runner.convert

    def counting(wav: Path, out: Path, cfg: object, **kw: object) -> object:
        calls.append(Path(out))
        return real(wav, out, cfg, **kw)  # type: ignore[arg-type]

    monkeypatch.setattr(runner, "convert", counting)
    result = run_bench(INPUTS, tmp_path, repeat=2, warmup=1)
    assert len(calls) == 3 and result.runs == 2  # one untimed warm-up per input
    assert result.warmup == 1
    assert run_bench(INPUTS, tmp_path / "w0", repeat=1, warmup=0).runs == 1


def test_default_inputs_are_shared_with_the_gate() -> None:
    from pare.bench.runner import DEFAULT_INPUTS, default_inputs

    paths = default_inputs(ROOT)
    assert [p.name for p in paths] == list(DEFAULT_INPUTS)
    assert all(p.is_file() for p in paths)
