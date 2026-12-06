"""T056 - downloaded voice models match the pinned lock (ADR 0003)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from pare.corpus.fetch import verify_voice_lock
from pare.corpus.rights import load_rights_dir
from pare.corpus.voices import load_voices

ROOT = Path(__file__).resolve().parents[2]


def _lock(tmp_path: Path, files: dict[str, bytes]) -> Path:
    lock = {
        "revision": "r",
        "files": {
            n: {"sha256": hashlib.sha256(b).hexdigest(), "size_bytes": len(b), "source": n}
            for n, b in files.items()
        },
    }
    path = tmp_path / "lock.json"
    path.write_text(json.dumps(lock), encoding="utf-8")
    return path


def test_matching_files_pass(tmp_path: Path) -> None:
    (tmp_path / "a.onnx").write_bytes(b"model-a")
    assert verify_voice_lock(tmp_path, _lock(tmp_path, {"a.onnx": b"model-a"})) == []


def test_missing_resized_and_altered_files_are_reported(tmp_path: Path) -> None:
    lock = _lock(tmp_path, {"a.onnx": b"aaaa", "b.onnx": b"bbbb", "c.onnx": b"cccc"})
    (tmp_path / "b.onnx").write_bytes(b"bbbbb")
    (tmp_path / "c.onnx").write_bytes(b"cccX")
    assert verify_voice_lock(tmp_path, lock) == [
        {"file": "a.onnx", "problem": "missing"},
        {"file": "b.onnx", "problem": "size"},
        {"file": "c.onnx", "problem": "sha256"},
    ]


@pytest.mark.skipif(
    not (ROOT / "models" / "piper").is_dir(), reason="BLOCKED: models not downloaded"
)
def test_installed_phase2_models_match_the_lock() -> None:
    lock = ROOT / "configs" / "voices" / "phase2-voices.lock.json"
    assert verify_voice_lock(ROOT / "models" / "piper", lock) == []


def test_every_phase2_voice_has_an_approved_rights_record_and_locked_model() -> None:
    lock = json.loads((ROOT / "configs" / "voices" / "phase2-voices.lock.json").read_text("utf-8"))
    rights = load_rights_dir()
    phase2 = [
        v
        for v in load_voices().values()
        if v.provider == "piper" and "libritts" not in v.base_model_id
    ]
    assert len(phase2) == 16
    for voice in phase2:
        assert rights[voice.rights_ref].approved, voice.voice_id
        assert voice.engine["model"] in lock["files"]
    reference = {v.identity_group for v in phase2 if v.fixed_role is None}
    assert len(reference) == 12
