"""Reference backend: the pinned cssimg CLI (commit 876c7ce) driven as a subprocess.

``encode`` writes the matrix as a lossless PNG (``pare.pxr.png``) and runs ``cssimg pxr encode``.
``decode`` runs ``cssimg pxr render`` to a PNG and reads it back with ``pare.pxr.png`` - it never
uses PARE's native PXR parser, so the reference stays an independent oracle (research R-002).
"""

from __future__ import annotations

import re
import shutil
import subprocess  # nosec B404
import sys
import tempfile
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from pare.errors import ConfigError, PareError, PxrRefused, VerificationError
from pare.pxr.png import read_png, write_png_rgb8
from pare.pxr.port import Profile, PxrLimits

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DIR = (
    REPO_ROOT / "external" / "cssimg" / "src" / "Cssimg.Cli" / "bin" / "Release" / "net10.0"
)
CSSIMG_COMMIT = "876c7ce6361732a84136ca0c8383f298a4b4682e"


def locate_cli(cli: Path | None = None) -> list[str] | None:
    """Command prefix for the built reference CLI, or ``None`` when the toolchain is missing."""
    if cli is not None:
        if cli.suffix == ".dll":
            dotnet = shutil.which("dotnet")
            return [dotnet, str(cli)] if dotnet and cli.is_file() else None
        return [str(cli)] if cli.is_file() else None
    exe = DEFAULT_DIR / ("Cssimg.Cli.exe" if sys.platform == "win32" else "Cssimg.Cli")
    if exe.is_file():
        return [str(exe)]
    dll = DEFAULT_DIR / "Cssimg.Cli.dll"
    dotnet = shutil.which("dotnet")
    if dll.is_file() and dotnet:
        return [dotnet, str(dll)]
    return None


class ReferenceCssimgCodec:
    name = "reference"
    version = f"cssimg@{CSSIMG_COMMIT}"

    def __init__(self, cli: Path | str | None = None, timeout_s: float = 120.0) -> None:
        self._cli = Path(cli) if cli is not None else None
        self._timeout = timeout_s

    def _command(self) -> list[str]:
        command = locate_cli(self._cli)
        if command is None:
            raise PareError(
                "E-REFERENCE-CODEC",
                "reference cssimg CLI is not built or .NET is "
                "missing (run tools/fetch_cssimg.py and dotnet build)",
                field="pxr.cssimg_cli",
                found="missing",
                required="external/cssimg Release build",
            )
        return command

    def _run(self, args: list[str]) -> str:
        try:
            done = subprocess.run(  # nosec B603
                [*self._command(), *args],
                capture_output=True,
                text=True,
                timeout=self._timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise PareError(
                "E-REFERENCE-CODEC",
                "reference CLI timed out",
                found=self._timeout,
                required="completion",
            ) from exc
        output = done.stdout + done.stderr
        if done.returncode == 0:
            return done.stdout
        if done.returncode == 2:
            rule = re.search(r"R-\d\d", output)
            raise PxrRefused(
                "E-PXR-SYNTAX",
                "reference codec refused the input",
                field="document",
                found=output.strip()[:200],
                required="valid PXR1",
                rule=rule.group(0) if rule else None,
            )
        if done.returncode == 1:
            raise VerificationError(
                "E-VERIFY-MISMATCH",
                "reference codec reported a lossy result",
                found=output.strip()[:200],
            )
        if done.returncode == 4:
            raise ConfigError(
                "E-REFERENCE-CODEC",
                "reference CLI rejected its arguments",
                found=output.strip()[:200],
            )
        raise PareError(
            "E-REFERENCE-CODEC",
            f"reference CLI failed (exit {done.returncode})",
            found=output.strip()[:200],
        )

    def encode(self, rgb: NDArray[np.uint8], *, profile: Profile = "readable") -> bytes:
        with tempfile.TemporaryDirectory(prefix="pare-ref-") as tmp:
            png = Path(tmp) / "matrix.png"
            out = Path(tmp) / "matrix.pxr"
            png.write_bytes(write_png_rgb8(rgb))
            self._run(
                [
                    "pxr",
                    "encode",
                    str(png),
                    "--from",
                    "image",
                    "--format",
                    "rgb",
                    "--pxr-profile",
                    profile,
                    "--out",
                    str(out),
                    "--json",
                ]
            )
            return out.read_bytes()

    def decode(self, data: bytes, *, limits: PxrLimits) -> NDArray[np.uint8]:
        with tempfile.TemporaryDirectory(prefix="pare-ref-") as tmp:
            doc = Path(tmp) / "doc.pxr"
            png = Path(tmp) / "doc.png"
            doc.write_bytes(data)
            self._run(
                [
                    "pxr",
                    "render",
                    str(doc),
                    "--out",
                    str(png),
                    "--raster",
                    "png",
                    "--force",
                    "--json",
                ]
            )
            return read_png(png.read_bytes(), limits)
