"""Counts from a pytest JUnit XML file. Skips whose message starts ``BLOCKED:`` are mandatory
tests whose prerequisite is missing; they make dependent criteria BLOCKED, never PASS."""

from __future__ import annotations

import xml.etree.ElementTree as ET  # nosec B405
from pathlib import Path
from typing import Any

from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked

NAME = "tests_summary"


def parse_junit(path: Path, *, prefixes: tuple[str, ...] = ()) -> dict[str, Any]:
    root = ET.parse(path).getroot()  # noqa: S314  # nosec B314
    counts = {"collected": 0, "passed": 0, "failed": 0, "skipped": 0, "xfail": 0, "blocked": 0}
    blocked_cases: list[str] = []
    failed_cases: list[str] = []
    for case in root.iter("testcase"):
        name = f"{case.get('classname', '')}.{case.get('name', '')}"
        if prefixes and not name.startswith(prefixes):
            continue
        counts["collected"] += 1
        skipped = case.find("skipped")
        if case.find("failure") is not None or case.find("error") is not None:
            counts["failed"] += 1
            failed_cases.append(name)
        elif skipped is not None:
            message = skipped.get("message", "")
            if skipped.get("type") == "pytest.xfail" or "xfail" in message:
                counts["xfail"] += 1
            else:
                counts["skipped"] += 1
                if "BLOCKED" in message:
                    counts["blocked"] += 1
                    blocked_cases.append(name)
        else:
            counts["passed"] += 1
    return {**counts, "blocked_cases": blocked_cases, "failed_cases": failed_cases}


def junit_metric(path: Path | None, prefixes: tuple[str, ...] = ()) -> MetricValue:
    if path is None or not path.is_file():
        return MetricValue(status="blocked", reason="no JUnit XML: run the gate with tests")
    summary = parse_junit(path, prefixes=prefixes)
    return MetricValue(
        observed=summary["failed"],
        denominator=summary["collected"],
        skipped_mandatory=summary["blocked"],
    )


def collect(ctx: CollectContext) -> Evidence:
    if ctx.junit_path is None or not ctx.junit_path.is_file():
        return blocked(NAME, "no JUnit XML: run the gate with tests")
    summary = parse_junit(ctx.junit_path)
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={"tests_failed": junit_metric(ctx.junit_path)},
        evidence=[ctx.rel(ctx.junit_path)],
        details=summary,
    )
