"""Batch outcome classification and exit-code priority (FR-001, contracts/cli.md exit codes)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pare.config.loader import config_from_dict
from pare.errors import ConfigError, VerificationError
from pare.pipeline import BatchItem, CancelToken, convert_batch
from pare.pipeline import batch as batch_module
from pare.pipeline.batch import _exit_code

SIGNALS = Path(__file__).resolve().parents[2] / "fixtures" / "signals"


@pytest.mark.parametrize(
    ("statuses", "code"),
    [
        (["succeeded"], 0),
        ([], 0),
        (["succeeded", "refused"], 2),
        (["refused", "failed"], 1),
        (["failed", "cancelled"], 6),
        (["error", "succeeded"], 5),
        (["error", "refused"], 2),
    ],
)
def test_exit_code_priority(statuses: list[str], code: int) -> None:
    assert _exit_code([BatchItem(f"x{i}", s) for i, s in enumerate(statuses)]) == code


def _raising(exc: Exception) -> Any:
    def fake(*_args: Any, **_kwargs: Any) -> Any:
        raise exc

    return fake


@pytest.mark.parametrize(
    ("exc", "status", "code"),
    [
        (VerificationError("E-VERIFY-MISMATCH", "mismatch"), "failed", "E-VERIFY-MISMATCH"),
        (ConfigError("E-ARGS", "bad"), "refused", "E-ARGS"),
        (RuntimeError("boom"), "error", "E-INTERNAL"),
    ],
)
def test_item_failures_never_abort_the_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, exc: Exception, status: str, code: str
) -> None:
    monkeypatch.setattr(batch_module, "convert", _raising(exc))
    cfg = config_from_dict({}, tmp_path)
    seen: list[BatchItem] = []
    report = convert_batch(
        [SIGNALS / "silence-1s.wav", SIGNALS / "tone-250hz-1s.wav"],
        tmp_path / "out",
        cfg,
        jobs=2,
        on_item=seen.append,
    )
    assert [i.status for i in report.items] == [status, status]
    assert report.items[0].refusal is not None and report.items[0].refusal["code"] == code
    assert len(seen) == 2 and report.counts == {status: 2}


def test_pre_cancelled_batch_and_token(tmp_path: Path) -> None:
    token = CancelToken()
    token.cancel()
    with pytest.raises(Exception) as info:
        token.raise_if_cancelled()
    assert getattr(info.value, "code", None) == "E-CANCELLED"
    cfg = config_from_dict({}, tmp_path)
    report = convert_batch([SIGNALS / "silence-1s.wav"], tmp_path / "out", cfg, cancel=token)
    assert report.items[0].status == "cancelled" and report.exit_code == 6


def test_jobs_outside_limit_refused(tmp_path: Path) -> None:
    cfg = config_from_dict({}, tmp_path)
    with pytest.raises(ConfigError) as info:
        convert_batch([], tmp_path, cfg, jobs=0)
    assert info.value.code == "E-ARGS"


def test_feature_config_by_id(tmp_path: Path) -> None:
    cfg = config_from_dict({}, tmp_path)
    from pare.pipeline import convert

    record = convert(
        SIGNALS / "tone-500hz-1s.wav", tmp_path, cfg, feature_config="pare-logmel-ref-v1"
    )
    assert record.status == "succeeded" and record.feature_config_id == "pare-logmel-ref-v1"
