"""SC-070: deterministic tests pass; core packages >= 90% line / 85% branch; project >= 85% line.

Reads a coverage.py JSON report (``coverage json``). Core packages for increment 001 are the ones
delivered by Phase 1 (research R-018)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue
from pare.evaluation.collectors.tests_summary import junit_metric, parse_junit

NAME = "coverage"
CORE_PACKAGES = ("pxr", "features", "audio", "quantize", "pipeline", "evaluation")


def _package(path: str) -> str | None:
    parts = path.replace("\\", "/").split("/")
    if "pare" not in parts:
        return None
    rest = parts[len(parts) - parts[::-1].index("pare") :]
    return rest[0] if len(rest) > 1 else ""


def summarize_coverage(path: Path) -> dict[str, Any]:
    report = json.loads(path.read_text(encoding="utf-8"))
    tally = {"core": [0, 0, 0, 0], "project": [0, 0, 0, 0]}
    for name, data in report.get("files", {}).items():
        package = _package(name)
        if package is None:
            continue
        s = data["summary"]
        figures = (
            s.get("num_statements", 0),
            s.get("covered_lines", 0),
            s.get("num_branches", 0),
            s.get("covered_branches", 0),
        )
        for key in ("project", "core") if package in CORE_PACKAGES else ("project",):
            tally[key] = [a + b for a, b in zip(tally[key], figures, strict=True)]

    def ratio(a: int, b: int) -> float:
        return round(a / b, 4) if b else 1.0

    core, project = tally["core"], tally["project"]
    return {
        "core_line": ratio(core[1], core[0]),
        "core_branch": ratio(core[3], core[2]),
        "project_line": ratio(project[1], project[0]),
        "core_statements": core[0],
        "core_branches": core[2],
        "project_statements": project[0],
    }


def collect(ctx: CollectContext) -> Evidence:
    metrics = {"tests_failed": junit_metric(ctx.junit_path)}
    details: dict[str, Any] = {"core_packages": list(CORE_PACKAGES)}
    evidence = []
    if ctx.junit_path is not None and ctx.junit_path.is_file():
        details["tests"] = parse_junit(ctx.junit_path)
        evidence.append(ctx.rel(ctx.junit_path))
    if ctx.coverage_path is not None and ctx.coverage_path.is_file():
        figures = summarize_coverage(ctx.coverage_path)
        details["coverage"] = figures
        evidence.append(ctx.rel(ctx.coverage_path))
        denominators = {
            "core_line": figures["core_statements"],
            "core_branch": figures["core_branches"],
            "project_line": figures["project_statements"],
        }
        for key, denominator in denominators.items():
            metrics[key] = MetricValue(observed=figures[key], denominator=denominator)
    else:
        for key in ("core_line", "core_branch", "project_line"):
            metrics[key] = MetricValue(status="blocked", reason="no coverage JSON report")
    return Evidence(
        collector=NAME, status="ok", metrics=metrics, evidence=evidence, details=details
    )
