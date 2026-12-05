"""Fetch the pinned cssimg reference codec into ``external/cssimg`` and verify the pin.

Why not a git submodule: this repository uses git's SHA-256 object format and cssimg uses SHA-1;
git refuses to nest a SHA-1 repository as a submodule of a SHA-256 one ("cannot add a submodule of
a different hash algorithm"). A pinned, verified checkout gives the same guarantee - one exact
reference commit - and ``external/`` is git-ignored.

Usage::

    python tools/fetch_cssimg.py            # clone (network) or reuse, then check out the pin
    python tools/fetch_cssimg.py --verify   # only verify an existing checkout (offline)
    python tools/fetch_cssimg.py --source <local clone or URL>
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CSSIMG_URL = "https://github.com/kontacthimanshu/css-approximation-of-an-image.git"
CSSIMG_COMMIT = "876c7ce6361732a84136ca0c8383f298a4b4682e"
DOTNET_SDK = "10.0.302"
TARGET = REPO_ROOT / "external" / "cssimg"
CONTRACT = "specs/003-pxr-compact-representation/contracts/pxr-format.md"


def _git(*args: str, cwd: Path | None = None) -> str:
    git = shutil.which("git")
    if git is None:
        raise SystemExit("git is not installed")
    result = subprocess.run(
        [git, *args], cwd=cwd, check=True, capture_output=True, text=True, timeout=600
    )
    return result.stdout.strip()


def verify(target: Path = TARGET) -> str:
    """Return the checked-out commit, raising if it is not the pin or the contract is missing."""
    if not (target / ".git").exists():
        raise SystemExit(f"{target} is not a git checkout; run tools/fetch_cssimg.py first")
    head = _git("rev-parse", "HEAD", cwd=target)
    if head != CSSIMG_COMMIT:
        raise SystemExit(f"external/cssimg is at {head}, expected pinned {CSSIMG_COMMIT}")
    if not (target / CONTRACT).is_file():
        raise SystemExit(f"normative contract missing: {CONTRACT}")
    return head


def fetch(source: str = CSSIMG_URL, target: Path = TARGET) -> str:
    if not (target / ".git").exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        _git("clone", "--quiet", source, str(target))
    _git("-c", "advice.detachedHead=false", "checkout", "--quiet", CSSIMG_COMMIT, cwd=target)
    return verify(target)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verify", action="store_true", help="verify only, never clone")
    parser.add_argument("--source", default=CSSIMG_URL, help="clone source (URL or local path)")
    args = parser.parse_args(argv)
    head = verify() if args.verify else fetch(args.source)
    print(f"cssimg pinned at {head}")
    print("build with: dotnet build external/cssimg/src/Cssimg.Cli -c Release")
    return 0


if __name__ == "__main__":
    sys.exit(main())
