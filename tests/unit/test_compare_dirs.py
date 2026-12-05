"""T066 (step 1) - directory comparison tool used by quickstart §4."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pare.tools.compare_dirs import compare, main


def _tree(root: Path) -> Path:
    (root / "sub").mkdir(parents=True)
    (root / "a.pxr").write_bytes(b"PXR1\n1,1\nRGB\n000000")
    (root / "sub" / "b.json").write_bytes(b"{}\n")
    return root


def test_identical(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    a, b = _tree(tmp_path / "a"), _tree(tmp_path / "b")
    assert compare(a, b) == []
    assert main([str(a), str(b), "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "identical": True,
        "differences": [],
        "excluded": [],
    }


def test_changed_missing_extra(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    a, b = _tree(tmp_path / "a"), _tree(tmp_path / "b")
    (b / "a.pxr").write_bytes(b"PXR1\n1,1\nRGB\n000001")
    (b / "sub" / "b.json").unlink()
    (b / "extra.txt").write_bytes(b"x")
    diffs = {d["path"]: d for d in compare(a, b)}
    assert diffs["a.pxr"]["kind"] == "changed"
    assert diffs["a.pxr"]["a_sha256"] != diffs["a.pxr"]["b_sha256"]
    assert diffs["sub/b.json"]["kind"] == "missing_in_b"
    assert diffs["sub/b.json"]["a_sha256"] and diffs["sub/b.json"]["b_sha256"] is None
    assert diffs["extra.txt"]["kind"] == "extra_in_b"
    assert main([str(a), str(b), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["identical"] is False and len(payload["differences"]) == 3


def test_run_logs_excluded_by_default_and_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, log in (("a", b"run 1"), ("b", b"run 2")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "x.pxr").write_bytes(b"same")
        (tmp_path / name / "convert-batch-report.jsonl").write_bytes(log)
    assert main([str(tmp_path / "a"), str(tmp_path / "b"), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["identical"] and out["excluded"] == ["convert-batch-report.jsonl"]
    assert main([str(tmp_path / "a"), str(tmp_path / "b"), "--exclude", ""]) == 1
    assert main([str(tmp_path / "a"), str(tmp_path / "b"), "--exclude", "*.pxr"]) == 1
