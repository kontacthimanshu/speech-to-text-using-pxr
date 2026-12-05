"""Generate ``fixtures/pxr-golden/`` with the pinned cssimg reference codec (task T027).

The reference CLI is the authority: every golden ``.pxr`` is produced by
``cssimg pxr encode <png> --from image --format rgb --pxr-profile readable --json``. Source matrices
are written as lossless 8-bit RGB PNGs by a minimal writer in this file (independent of PARE's own
PNG module) and stored as ``<name>.matrix.npy`` (uint8, H x W x 3). ``provenance.json`` records
the cssimg commit, .NET SDK, command lines and SHA-256 of every file.

Usage: python tools/generate_pxr_golden.py [--skip-build]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
CSSIMG = REPO / "external" / "cssimg"
CLI_DIR = CSSIMG / "src" / "Cssimg.Cli" / "bin" / "Release" / "net10.0"
OUT = REPO / "fixtures" / "pxr-golden"
BUILD = [
    "dotnet",
    "build",
    str(CSSIMG / "src" / "Cssimg.Cli"),
    "-c",
    "Release",
    "-p:WarningsNotAsErrors=NU1901%3BNU1902%3BNU1903%3BNU1904",
]


def png_rgb8(rgb: np.ndarray) -> bytes:
    """Minimal lossless PNG writer: 8-bit truecolour, filter 0, single IDAT."""
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].astype(np.uint8).tobytes() for y in range(h))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def gray(values: np.ndarray) -> np.ndarray:
    v = values.astype(np.uint8)
    return np.repeat(v[:, :, None], 3, axis=2)


def matrices() -> dict[str, np.ndarray]:
    rng = np.random.Generator(np.random.PCG64(1))
    ramp = (np.arange(80 * 99).reshape(80, 99) % 256).astype(np.uint8)
    alternating = np.zeros((80, 64), dtype=np.uint8)
    alternating[:, :32] = 40
    alternating[:, 32:] = 200
    alternating[1::2] = alternating[1::2][:, ::-1]
    few = rng.integers(0, 12, size=(80, 120)).astype(np.uint8) * 20
    spanning = np.zeros((10, 7), dtype=np.uint8)
    spanning.reshape(-1)[5:40] = 128  # a run that crosses several row boundaries
    return {
        "g-1x1": gray(np.array([[37]])),
        "g-1x4096": gray(np.arange(4096).reshape(1, 4096) % 256),
        "g-80x1": gray(np.arange(80).reshape(80, 1) * 3),
        "g-80x99-ramp": gray(ramp),
        "g-80x3999-random": gray(rng.integers(0, 256, size=(80, 3999))),
        "g-80x50-uniform": gray(np.full((80, 50), 77)),
        "g-80x64-alternating-rle": gray(alternating),
        "g-80x120-palette": gray(few),
        "g-10x7-runs-span-rows": gray(spanning),
        "rgb-16x16-random": rng.integers(0, 256, size=(16, 16, 3)).astype(np.uint8),
    }


def sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def cli_path() -> list[str]:
    exe = CLI_DIR / ("Cssimg.Cli.exe" if sys.platform == "win32" else "Cssimg.Cli")
    if exe.is_file():
        return [str(exe)]
    return ["dotnet", str(CLI_DIR / "Cssimg.Cli.dll")]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--skip-build", action="store_true")
    args = parser.parse_args(argv)
    head = (CSSIMG / ".git" / "HEAD").read_text(encoding="utf-8").strip()
    if not args.skip_build:
        subprocess.run(BUILD, check=True, capture_output=True, timeout=900)
    sdk = subprocess.run(
        ["dotnet", "--version"], cwd=CSSIMG, check=True, capture_output=True, text=True
    ).stdout.strip()
    OUT.mkdir(parents=True, exist_ok=True)
    records = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, rgb in matrices().items():
            png = Path(tmp) / f"{name}.png"
            png.write_bytes(png_rgb8(rgb))
            target = OUT / f"{name}.pxr"
            if target.exists():
                target.unlink()
            command = [
                *cli_path(),
                "pxr",
                "encode",
                str(png),
                "--from",
                "image",
                "--format",
                "rgb",
                "--pxr-profile",
                "readable",
                "--out",
                str(target),
                "--json",
            ]
            result = subprocess.run(command, capture_output=True, text=True, timeout=600)
            if result.returncode != 0:
                raise SystemExit(f"cssimg failed for {name}: {result.stdout}{result.stderr}")
            report = json.loads(result.stdout)
            np.save(OUT / f"{name}.matrix.npy", rgb, allow_pickle=False)
            records.append(
                {
                    "name": name,
                    "shape": list(rgb.shape),
                    "command": ["cssimg", *command[len(cli_path()) :]],
                    "pxr": f"{name}.pxr",
                    "pxr_sha256": sha256(target),
                    "matrix": f"{name}.matrix.npy",
                    "matrix_sha256": sha256(OUT / f"{name}.matrix.npy"),
                    "reference_report_status": report.get("status", report.get("outcome")),
                }
            )
    provenance = {
        "generator": "tools/generate_pxr_golden.py",
        "cssimg_repository": "https://github.com/kontacthimanshu/css-approximation-of-an-image.git",
        "cssimg_commit": head,
        "dotnet_sdk": sdk,
        "build": [
            "dotnet",
            "build",
            "external/cssimg/src/Cssimg.Cli",
            "-c",
            "Release",
            "-p:WarningsNotAsErrors=NU1901%3BNU1902%3BNU1903%3BNU1904",
        ],
        "fixtures": records,
    }
    (OUT / "provenance.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"wrote {len(records)} golden documents with cssimg {head[:7]} (SDK {sdk})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
