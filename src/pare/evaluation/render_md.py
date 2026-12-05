"""Markdown gate report rendered strictly from the JSON model: every figure printed here is a
value of :class:`EvidenceReport`, serialised exactly as in ``gate-report.json``."""

from __future__ import annotations

import json
from typing import Any

from pare.evaluation.report_schema import EvidenceReport


def _v(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, str):
        return value
    return json.dumps(value)


def render_markdown(report: EvidenceReport) -> str:
    lines = [
        f"# Gate report: {report.gate_id} (phase {_v(report.phase)})",
        "",
        f"**Status: {report.status}**"
        + (
            f" - awaiting owner: {', '.join(report.awaiting_owner)}"
            if report.awaiting_owner
            else ""
        ),
        "",
        "A PASS with criteria awaiting the owner means the evidence is complete, not that the "
        "phase is complete; only the project owner approves phase completion.",
        "",
        "| Field | Value |",
        "|-------|-------|",
        f"| gate_version | {report.gate_version} |",
        f"| gate_sha256 | `{report.gate_sha256}` |",
        f"| generated_at | {report.generated_at} |",
        f"| revision | `{_v(report.revision.git)}` dirty={_v(report.revision.dirty)} |",
        f"| cssimg_commit | `{_v(report.revision.cssimg_commit)}` |",
        f"| env_fingerprint_id | `{report.environment['env_fingerprint_id']}` |",
        f"| feature_config | {report.feature_config.id} `{report.feature_config.sha256}` |",
        "",
        "## Criteria",
        "",
        "| Criterion | Requirements | Status | Metric | Observed | Numerator | Denominator | "
        "Threshold | Uncertainty | Reason |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for c in report.criteria:
        threshold = f"{c.threshold.op} {_v(c.threshold.value)}" if c.threshold else "-"
        interval = (
            f"{c.uncertainty.method} [{_v(c.uncertainty.low)}, {_v(c.uncertainty.high)}]"
            + (" small sample" if c.uncertainty.small_sample else "")
            if c.uncertainty
            else "-"
        )
        reason = (c.reason or "-").replace("|", "/")
        lines.append(
            f"| {c.id} | {', '.join(c.requirements)} | {c.status} | {_v(c.metric)} | "
            f"{_v(c.observed)} | {_v(c.numerator)} | {_v(c.denominator)} | {threshold} | "
            f"{interval} | {reason} |"
        )
        for check in c.checks[1:]:
            lines.append(
                f"| {c.id} / {check.metric} | | {check.status} | {check.metric} | "
                f"{_v(check.observed)} | {_v(check.numerator)} | {_v(check.denominator)} | "
                f"{check.threshold.op} {_v(check.threshold.value)} | - | "
                f"{(check.reason or '-').replace('|', '/')} |"
            )
    t = report.tests
    lines += [
        "",
        "## Tests and coverage",
        "",
        f"collected {_v(t.collected)}, passed {_v(t.passed)}, failed {_v(t.failed)}, "
        f"skipped {_v(t.skipped)} (blocked {_v(t.blocked)}), xfail {_v(t.xfail)}",
        "",
        f"core line {_v(report.coverage.core_line)}, core branch "
        f"{_v(report.coverage.core_branch)}, project line {_v(report.coverage.project_line)}",
        "",
        "## Resources and baselines",
        "",
        *(f"- {k}: {_v(v)}" for k, v in sorted(report.resources.items())),
        *(f"- {k}: {_v(v)}" for k, v in sorted(report.baselines.items())),
        "",
        "## Manifests",
        "",
        *(f"- {m.id}: `{m.sha256}`" for m in report.manifests),
        "",
        "## Known weaknesses / unfavourable results",
        "",
        *(f"- {w}" for w in report.known_weaknesses or ["none recorded"]),
        "",
        "## Owner approval",
        "",
        "Not recorded by tooling (approved_by, date and decision are null).",
        "",
    ]
    return "\n".join(lines)
