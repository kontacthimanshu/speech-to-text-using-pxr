"""Enforce PARE's per-package coverage thresholds from a coverage.py JSON report (research R-018).

Core packages (increment 001): pare.pxr, pare.features, pare.audio, pare.quantize, pare.pipeline,
pare.evaluation - each >= 90% line and >= 85% branch. Whole package >= 85% line. Exit 0 when all
thresholds hold, 1 otherwise; a per-package table is printed either way.

Usage: python tools/check_coverage.py coverage.json
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

CORE_PACKAGES = (
    "pxr",
    "features",
    "audio",
    "quantize",
    "pipeline",
    "evaluation",
    "vocabulary",
    "dictionary",
    "matching",
    "recognition",
)
CORE_LINE = 0.90
CORE_BRANCH = 0.85
PROJECT_LINE = 0.85


@dataclass
class Tally:
    statements: int = 0
    covered: int = 0
    branches: int = 0
    covered_branches: int = 0

    def add(self, summary: dict[str, int]) -> None:
        self.statements += int(summary.get("num_statements", 0))
        self.covered += int(summary.get("covered_lines", 0))
        self.branches += int(summary.get("num_branches", 0))
        self.covered_branches += int(summary.get("covered_branches", 0))

    @property
    def line(self) -> float:
        return self.covered / self.statements if self.statements else 1.0

    @property
    def branch(self) -> float:
        return self.covered_branches / self.branches if self.branches else 1.0


def _package_of(path: str) -> str | None:
    parts = path.replace("\\", "/").split("/")
    if "pare" not in parts:
        return None
    index = len(parts) - 1 - parts[::-1].index("pare")
    rest = parts[index + 1 :]
    return rest[0] if len(rest) > 1 else ""


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    report_path = Path(args[0] if args else "coverage.json")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    project = Tally()
    packages: dict[str, Tally] = {}
    for path, data in report.get("files", {}).items():
        package = _package_of(path)
        if package is None:
            continue
        summary = data.get("summary", {})
        project.add(summary)
        packages.setdefault(package, Tally()).add(summary)

    ok = True
    print(f"{'package':<22}{'line':>9}{'branch':>9}  status")
    for name in CORE_PACKAGES:
        tally = packages.get(name)
        if tally is None or tally.statements == 0:
            print(f"pare.{name:<17}{'-':>9}{'-':>9}  FAIL (no measured code)")
            ok = False
            continue
        good = tally.line >= CORE_LINE and tally.branch >= CORE_BRANCH
        ok &= good
        print(
            f"pare.{name:<17}{tally.line:>9.1%}{tally.branch:>9.1%}  "
            f"{'ok' if good else 'FAIL'} "
            f"(core: >= {CORE_LINE:.0%} line, >= {CORE_BRANCH:.0%} branch)"
        )
    project_ok = project.line >= PROJECT_LINE
    ok &= project_ok
    print(
        f"{'pare (project)':<22}{project.line:>9.1%}{project.branch:>9.1%}  "
        f"{'ok' if project_ok else 'FAIL'} (project: >= {PROJECT_LINE:.0%} line)"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
