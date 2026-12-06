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
    if report.phase2:
        lines += render_phase2(report.phase2)
    return "\n".join(lines)


def _pct(value: Any) -> str:
    return "-" if value is None else f"{100 * float(value):.2f}%"


def render_phase2(p: dict[str, Any]) -> list[str]:
    """Phase 2 sections: every figure is a value of ``report.phase2``."""
    hc = p.get("human_coverage", {})
    lines = [
        "## Phase 2: recognition evidence",
        "",
        f"Corpus pin: {_v(p.get('corpus'))}. Results are on the frozen test role, `primary:pxr` "
        "unless stated; synthetic enrolled voices, unseen voices and human speech are never "
        "pooled.",
        "",
        "### Human coverage (SC-201-human)",
        "",
        f"- cohort speakers covering every word with >= 3 held-out trials: "
        f"{len(hc.get('cohort_speakers_covering', []))} of 3 "
        f"({', '.join(hc.get('cohort_speakers_covering', [])) or 'none'})",
        f"- partially covered cohort speakers: {len(hc.get('cohort_gaps', {}))}",
        f"- synthetic voices covering every word: {len(hc.get('synthetic_voices_covering', []))}",
        f"- Speech Commands (supplementary, INFO) words: "
        f"{len(hc.get('supplementary_per_word', {}))}",
        "",
    ]
    if hc.get("supplementary_per_word"):
        lines += ["| Word (Speech Commands) | n | top-1 |", "|---|---|---|"]
        lines += [
            f"| {w} | {v['n']} | {_pct(v['top1'])} |"
            for w, v in sorted(hc["supplementary_per_word"].items())
        ]
        lines.append("")
    lines += ["### Most frequent confusions (clean, in-vocabulary)", ""]
    if p.get("top_confusions"):
        lines += ["| Source | Truth | Top-1 | Count |", "|---|---|---|---|"]
        lines += [
            f"| {c['source']} | {c['truth']} | {c['top1']} | {c['count']} |"
            for c in p["top_confusions"]
        ]
    else:
        lines.append("No confusions.")
    lines += ["", "Full matrices: `confusion-synthetic.csv`, `confusion-human.csv`.", ""]
    if p.get("per_speaker"):
        lines += [
            "### Per speaker (clean)",
            "",
            "| Source | Speaker | n in-vocab | top-1 | top-3 | false rejection | n unknown | "
            "unknown rejection |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for r in p["per_speaker"]:
            lines.append(
                f"| {r['source']} | {r['speaker']} | {r['n_invocab']} | {_pct(r['top1'] or None)} "
                f"| {_pct(r['top3'] or None)} | {_pct(r['invocab_false_rejection'] or None)} | "
                f"{r['n_unknown']} | {_pct(r['unknown_rejection'] or None)} |"
            )
        lines.append("")
    rej = p.get("rejection", {})
    rule = rej.get("rule") or {}
    point = rej.get("operating_point") or {}
    lines += [
        "### Rejection (frozen rule)",
        "",
        f"- tau_distance {_v(rule.get('tau_distance'))}, tau_margin {_v(rule.get('tau_margin'))}"
        f", rule `{_v(rule.get('content_sha256'))}`",
        f"- operating point on test ({_v(point.get('population'))}): unknown rejection "
        f"{_pct((point.get('unknown_rejection') or {}).get('value'))}, in-vocabulary false "
        f"rejection {_pct((point.get('invocab_false_rejection') or {}).get('value'))}",
        "- trade-off curves: `tradeoff-validation.csv`, `tradeoff-test.csv`, `tradeoff.png`",
        "",
        "### Noise conditions (SC-204, 10 dB SNR, seeded)",
        "",
    ]
    for key, m in sorted((p.get("noise") or {}).items()):
        if m is not None:
            lines.append(
                f"- {key}: {_pct(m.get('observed'))} "
                f"({_v(m.get('numerator'))}/{_v(m.get('denominator'))})"
            )
    lines.append("")
    names = p.get("representation_names", [])
    if p.get("representations"):
        lines += [
            "### Representation comparison (identical trials)",
            "",
            "| Condition | Source | Metric | n | " + " | ".join(names) + " |",
            "|---|---|---|---|" + "---|" * len(names),
        ]
        for row in p["representations"]:
            lines.append(
                f"| {row['condition']} | {row['source']} | {row['metric']} | "
                f"{_v(row['denominator'])} | " + " | ".join(_pct(v) for v in row["values"]) + " |"
            )
        lines += ["", "Details with intervals: `representation-comparison.md`.", ""]
    lines += ["### Evidence files", "", *(f"- `{f}`" for f in p.get("figures", [])), ""]
    return lines
