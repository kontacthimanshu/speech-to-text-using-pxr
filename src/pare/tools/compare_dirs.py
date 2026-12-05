"""Compare two directory trees by SHA-256 (quickstart §4 determinism check).

Usage: ``python -m pare.tools.compare_dirs A B [--json] [--exclude GLOB ...]`` - exit 0 when
identical, 1 otherwise.

Run logs such as ``convert-batch-report.jsonl`` record per-run conversion ids and timings by
design, so they are excluded by default; every excluded path is listed in the output. Pass
``--exclude ""`` to compare every file, or one or more ``--exclude GLOB`` to choose the set.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT_EXCLUDES = ("convert-batch-report.jsonl",)


def _excluded(path: str, patterns: tuple[str, ...]) -> bool:
    name = path.rsplit("/", 1)[-1]
    return any(p and (fnmatch.fnmatch(path, p) or fnmatch.fnmatch(name, p)) for p in patterns)


def _hashes(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): "sha256:" + hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def compare(a: Path, b: Path, excludes: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    left, right = _hashes(Path(a)), _hashes(Path(b))
    diffs: list[dict[str, Any]] = []
    for path in sorted(left.keys() | right.keys()):
        if _excluded(path, excludes):
            continue
        la, rb = left.get(path), right.get(path)
        if la == rb:
            continue
        kind = "changed" if la and rb else ("missing_in_b" if la else "extra_in_b")
        diffs.append({"path": path, "kind": kind, "a_sha256": la, "b_sha256": rb})
    return diffs


def excluded_paths(a: Path, b: Path, excludes: tuple[str, ...]) -> list[str]:
    paths = _hashes(Path(a)).keys() | _hashes(Path(b)).keys()
    return sorted(p for p in paths if _excluded(p, excludes))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="compare two directory trees by SHA-256")
    parser.add_argument("a", type=Path)
    parser.add_argument("b", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--exclude",
        action="append",
        default=None,
        metavar="GLOB",
        help=f"skip matching files (default: {', '.join(DEFAULT_EXCLUDES)}; '' compares all)",
    )
    args = parser.parse_args(argv)
    excludes = tuple(args.exclude) if args.exclude is not None else DEFAULT_EXCLUDES
    diffs = compare(args.a, args.b, excludes)
    skipped = excluded_paths(args.a, args.b, excludes)
    if args.json:
        print(
            json.dumps(
                {"identical": not diffs, "differences": diffs, "excluded": skipped},
                sort_keys=True,
            )
        )
    else:
        for d in diffs:
            print(f"{d['kind']:<13} {d['path']}  a={d['a_sha256']}  b={d['b_sha256']}")
        if skipped:
            print(f"excluded (run logs): {', '.join(skipped)}")
        print("identical" if not diffs else f"{len(diffs)} difference(s)")
    return 0 if not diffs else 1


if __name__ == "__main__":
    sys.exit(main())
