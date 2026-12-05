"""T012 - environment fingerprint (data-model §17, SC-074)."""

from __future__ import annotations

import platform
import re
from pathlib import Path

import pytest

from pare.provenance import env as env_mod
from pare.provenance.env import environment_fingerprint


def test_fingerprint_fields(repo_root: Path) -> None:
    fp = environment_fingerprint(repo_root)
    assert fp.os
    assert fp.cpu_model
    assert fp.logical_cores >= 1
    assert fp.threads_used == 1
    assert fp.ram_bytes > 0
    assert fp.python_version == platform.python_version()
    assert re.match(r"^sha256:[0-9a-f]{64}$", fp.lock_sha256 or "")
    assert fp.numpy_version and fp.scipy_version
    assert isinstance(fp.blas, dict)
    assert re.match(r"^sha256:[0-9a-f]{64}$", fp.env_id)


def test_optional_tools_are_null_when_absent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(env_mod.shutil, "which", lambda _name: None)
    fp = environment_fingerprint(tmp_path)
    assert fp.dotnet_version is None
    assert fp.cssimg_commit is None
    assert fp.piper_version is None
    assert fp.espeak_ng_version is None
    assert fp.lock_sha256 is None


def test_env_id_is_stable_and_has_no_timestamp(repo_root: Path) -> None:
    a = environment_fingerprint(repo_root)
    b = environment_fingerprint(repo_root)
    assert a.env_id == b.env_id
    dumped = a.model_dump()
    assert not any("time" in key or "date" in key for key in dumped)
