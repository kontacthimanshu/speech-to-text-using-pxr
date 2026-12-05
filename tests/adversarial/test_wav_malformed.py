"""T029 - each malformed WAV fixture is refused with its declared code, cheaply, no writes."""

from __future__ import annotations

import json
import tracemalloc
from pathlib import Path

import pytest

from pare.audio import load_wav
from pare.config.limits import Limits
from pare.errors import AudioRefused

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "wav-malformed"
MANIFEST: dict[str, str] = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))


def test_manifest_covers_task_list() -> None:
    assert len(MANIFEST) >= 18


@pytest.mark.parametrize(("name", "code"), sorted(MANIFEST.items()))
def test_refused_with_declared_code(name: str, code: str, tmp_path: Path) -> None:
    before = sorted(tmp_path.rglob("*"))
    tracemalloc.start()
    try:
        with pytest.raises(AudioRefused) as info:
            load_wav(FIXTURES / name, Limits())
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert info.value.code == code, info.value.message
    assert info.value.exit_code == 2
    assert peak < 64 * 1024 * 1024
    assert sorted(tmp_path.rglob("*")) == before
