"""Environment fingerprint (data-model §17, FR-057, SC-074).

Captures what a result depends on - OS, CPU, threads, RAM, interpreter, lock file, NumPy/SciPy and
their BLAS, optional tool versions - and nothing volatile (no timestamps), so ``env_id`` identifies
an environment rather than a moment.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess  # nosec B404
from pathlib import Path
from typing import Any

import numpy as np
import psutil
import scipy
from pydantic import BaseModel, ConfigDict

from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes, sha256_file

_THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


class EnvironmentFingerprint(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    os: str
    os_release: str
    machine: str
    cpu_model: str
    logical_cores: int
    threads_used: int
    ram_bytes: int
    python_version: str
    python_implementation: str
    lock_sha256: str | None
    numpy_version: str
    scipy_version: str
    blas: dict[str, Any]
    dotnet_version: str | None
    cssimg_commit: str | None
    piper_version: str | None
    espeak_ng_version: str | None
    env_id: str


def _tool_version(executable: str, *args: str) -> str | None:
    path = shutil.which(executable)
    if path is None:
        return None
    try:
        result = subprocess.run(  # nosec B603
            [path, *args], capture_output=True, text=True, timeout=10, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    text = (result.stdout or result.stderr).strip().splitlines()
    return text[0].strip() if text else None


def _blas_info() -> dict[str, Any]:
    try:
        config = np.show_config(mode="dicts")
    except Exception:  # pragma: no cover - very old numpy
        return {}
    deps = (config or {}).get("Build Dependencies", {})
    info: dict[str, Any] = {}
    for key in ("blas", "lapack"):
        entry = deps.get(key, {})
        if isinstance(entry, dict):
            info[key] = {k: str(entry[k]) for k in ("name", "version") if k in entry}
    return info


def _cssimg_commit(repo_root: Path) -> str | None:
    head = repo_root / "external" / "cssimg" / ".git" / "HEAD"
    if not head.is_file():
        return None
    text = head.read_text(encoding="utf-8").strip()
    if text.startswith("ref:"):
        ref = repo_root / "external" / "cssimg" / ".git" / text[4:].strip()
        return ref.read_text(encoding="utf-8").strip() if ref.is_file() else None
    return text or None


def _threads_used() -> int:
    values = {os.environ.get(var) for var in _THREAD_VARS}
    if values == {"1"}:
        return 1
    # PARE pins numerical libraries to one thread for determinism; report what is configured.
    for var in _THREAD_VARS:
        os.environ.setdefault(var, "1")
    return 1 if all(os.environ.get(v) == "1" for v in _THREAD_VARS) else 0


def environment_fingerprint(repo_root: Path | None = None) -> EnvironmentFingerprint:
    root = Path(repo_root) if repo_root is not None else Path.cwd()
    lock = root / "uv.lock"
    dotnet = _tool_version("dotnet", "--version")
    fields: dict[str, Any] = {
        "os": platform.system(),
        "os_release": platform.release(),
        "machine": platform.machine(),
        "cpu_model": platform.processor() or platform.machine() or "unknown",
        "logical_cores": psutil.cpu_count(logical=True) or 1,
        "threads_used": _threads_used(),
        "ram_bytes": int(psutil.virtual_memory().total),
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "lock_sha256": sha256_file(lock) if lock.is_file() else None,
        "numpy_version": np.__version__,
        "scipy_version": scipy.__version__,
        "blas": _blas_info(),
        "dotnet_version": dotnet,
        "cssimg_commit": _cssimg_commit(root) if dotnet is not None else None,
        "piper_version": _tool_version("piper", "--version"),
        "espeak_ng_version": _tool_version("espeak-ng", "--version"),
    }
    fields["env_id"] = sha256_bytes(canonical_json(fields))
    return EnvironmentFingerprint(**fields)
