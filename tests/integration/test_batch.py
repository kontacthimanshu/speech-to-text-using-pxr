"""T048 - deterministic, bounded, cancellable batch conversion."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from pare.errors import ConfigError
from pare.pipeline import CancelToken, convert_batch

ROOT = Path(__file__).resolve().parents[2]
SIGNALS = ROOT / "fixtures" / "signals"
INPUTS = [
    "tone-250hz-1s.wav",
    "tone-500hz-1s.wav",
    "clip-561-samples.wav",
    "silence-1s.wav",
    "impulse-0.5s.wav",
    "tone-4000hz-1s.wav",
]


def _inputs(folder: Path, *, bad: bool = False) -> Path:
    folder.mkdir()
    for name in INPUTS:
        shutil.copy(SIGNALS / name, folder / name)
    if bad:
        shutil.copy(ROOT / "fixtures" / "wav-malformed" / "mulaw.wav", folder / "b-bad.wav")
    return folder


def _digests(folder: Path) -> dict[str, str]:
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.iterdir())
        if p.suffix != ".jsonl"
    }


def test_sorted_order_and_jobs_identical(tmp_path: Path, make_config: Any) -> None:
    src = _inputs(tmp_path / "in")
    files = list(src.iterdir())[::-1]
    one = convert_batch(files, tmp_path / "o1", make_config(), jobs=1)
    four = convert_batch(files, tmp_path / "o4", make_config(), jobs=4)
    assert [Path(i.path).name for i in one.items] == sorted(INPUTS)
    assert [Path(i.path).name for i in four.items] == sorted(INPUTS)
    assert one.exit_code == four.exit_code == 0
    assert _digests(tmp_path / "o1") == _digests(tmp_path / "o4")
    assert len(_digests(tmp_path / "o1")) == 3 * len(INPUTS)


def test_partial_failure_does_not_abort(tmp_path: Path, make_config: Any) -> None:
    src = _inputs(tmp_path / "in", bad=True)
    report_path = tmp_path / "report.jsonl"
    report = convert_batch(
        sorted(src.iterdir()), tmp_path / "o", make_config(), jobs=2, report_path=report_path
    )
    statuses = {Path(i.path).name: i.status for i in report.items}
    assert statuses["b-bad.wav"] == "refused"
    assert sum(s == "succeeded" for s in statuses.values()) == len(INPUTS)
    assert report.exit_code == 2
    lines = [json.loads(x) for x in report_path.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == len(INPUTS) + 1
    bad = next(x for x in lines if x["path"].endswith("b-bad.wav"))
    assert bad["refusal"]["code"] == "E-AUDIO-UNSUPPORTED-FORMAT"


def test_cancel_mid_batch(tmp_path: Path, make_config: Any) -> None:
    src = _inputs(tmp_path / "in")
    token = CancelToken()
    seen: list[str] = []

    def on_item(item: Any) -> None:
        seen.append(item.status)
        if len(seen) == 2:
            token.cancel()

    report = convert_batch(
        sorted(src.iterdir()), tmp_path / "o", make_config(), jobs=1, cancel=token, on_item=on_item
    )
    done = [i for i in report.items if i.status == "succeeded"]
    assert len(done) == 2
    assert all(i.status == "cancelled" for i in report.items[2:])
    assert report.exit_code == 6
    produced = {
        p.name.removesuffix(".meta.json").removesuffix(".pxr").removesuffix(".logmel.npy")
        for p in (tmp_path / "o").iterdir()
    }
    assert produced == {Path(i.path).stem for i in done}


def test_jobs_above_limit_refused(tmp_path: Path, make_config: Any) -> None:
    with pytest.raises(ConfigError):
        convert_batch([SIGNALS / "tone-250hz-1s.wav"], tmp_path / "o", make_config(), jobs=9)
