"""``pare corpus to-pxr``: converts a frozen split's samples once (resumable)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pare.cli.main import main
from pare.corpus.pxr_store import CorpusPxr
from pare.corpus.registry import CorpusStore

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


def test_to_pxr_converts_then_is_resumable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    shutil.copytree(FIXTURES, tmp_path / "data")
    pxr_dir = tmp_path / "data" / "corpus" / "pxr"
    victims = sorted(pxr_dir.glob("*.pxr"))[:3]
    for v in victims:
        for f in pxr_dir.glob(v.stem + ".*"):
            f.unlink()
    (tmp_path / "pare.toml").write_text('[paths]\ndata_root = "data"\n', encoding="utf-8")
    cfg = ["--config", str(tmp_path / "pare.toml"), "--json"]
    assert main([*cfg, "corpus", "to-pxr", "--split", "fixture-v1", "--jobs", "2"]) == 0
    doc = json.loads(capsys.readouterr().out)
    store = CorpusStore(tmp_path / "data")
    referenced = {s.checksums["wav"] for s in store.samples()}
    missing = [v for v in victims if f"sha256:{v.stem}" in referenced]
    assert doc["converted"] == len(missing) > 0
    assert all(v.is_file() for v in missing)
    assert main([*cfg, "corpus", "to-pxr", "--split", "fixture-v1"]) == 0
    assert json.loads(capsys.readouterr().out)["converted"] == 0
    assert CorpusPxr(tmp_path / "data").root == pxr_dir
