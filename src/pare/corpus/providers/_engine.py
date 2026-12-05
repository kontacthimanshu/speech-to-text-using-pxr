"""Shared subprocess handling for local engines: list args, no shell, bounded time."""

from __future__ import annotations

import subprocess  # nosec B404
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pare.corpus.providers.base import PermanentProviderError, TransientProviderError

Runner = Callable[..., subprocess.CompletedProcess[bytes]]
OUT = "{out}"


def run_engine(
    runner: Runner | None, args: list[str], stdin: bytes, timeout_s: float, provider: str
) -> bytes:
    """Run ``args`` (``{out}`` = temp WAV path) and return the WAV bytes the engine wrote."""
    call = runner or subprocess.run
    with tempfile.TemporaryDirectory(prefix="pare-tts-") as tmp:
        out = str(Path(tmp) / "out.wav")
        argv = [out if a == OUT else a for a in args]
        try:
            proc = call(argv, input=stdin, capture_output=True, timeout=timeout_s, check=False)
        except subprocess.TimeoutExpired as exc:
            raise TransientProviderError(
                "E-PROVIDER-TRANSIENT",
                f"{provider} timed out",
                field="provider",
                found=f"{timeout_s} s",
                required="completion within timeout",
            ) from exc
        except OSError as exc:
            raise PermanentProviderError(
                "E-PROVIDER-UNAVAILABLE",
                f"{provider} could not start",
                field="provider",
                found=type(exc).__name__,
                required="installed engine",
            ) from exc
        if proc.returncode != 0:
            raise PermanentProviderError(
                "E-PROVIDER-PERMANENT",
                f"{provider} exited with {proc.returncode}",
                field="provider",
                found=proc.returncode,
                required=0,
            )
        path = Path(out)
        if not path.is_file() or path.stat().st_size == 0:
            raise PermanentProviderError(
                "E-PROVIDER-PERMANENT",
                f"{provider} wrote no audio",
                field="provider",
                found="no output",
                required="WAV",
            )
        return path.read_bytes()


def engine_version(runner: Runner | None, executable: str) -> str:
    call = runner or subprocess.run
    try:
        proc: Any = call([executable, "--version"], capture_output=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    text = (proc.stdout or b"").decode("utf-8", "replace").strip().splitlines()
    return text[0].strip() if text else "unknown"


def require_executable(executable: str | None, provider: str) -> str:
    if not executable:
        raise PermanentProviderError(
            "E-PROVIDER-UNAVAILABLE",
            f"{provider} executable not found",
            field="executable",
            found=None,
            required=f"{provider} on PATH or providers.{provider}",
        )
    return executable
