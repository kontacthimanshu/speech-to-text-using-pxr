"""Regression: package data under src/ was silently git-ignored by a bare `data/` rule, so a clean
clone lacked the phoneme inventory and lexicons (found by the T132 clean-checkout gate run)."""

from __future__ import annotations

import shutil
import subprocess  # nosec B404
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(shutil.which("git") is None, reason="git not available")
def test_no_committed_tree_file_is_git_ignored() -> None:
    trees = ("src", "tests", "fixtures", "configs", "tools", "docs", "benchmarks", "specs")
    files = [
        p.relative_to(ROOT).as_posix()
        for tree in trees
        for p in (ROOT / tree).rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    ]
    assert any("/phonetics/data/" in f for f in files)
    done = subprocess.run(  # nosec B603 B607
        ["git", "check-ignore", "--no-index", "--stdin"],
        input="\n".join(files),
        capture_output=True,
        text=True,
        cwd=ROOT,
        check=False,
    )
    assert done.stdout.split() == [], f"git-ignored source files: {done.stdout.split()}"
