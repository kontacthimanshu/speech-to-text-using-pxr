"""The four representations on identical trials (research R2-012; SC-073 extension).

``quantized-float`` versus ``pxr`` isolates serialisation and should differ on no trial (SC-101);
``float-logmel`` versus ``quantized-float`` isolates quantisation; ``waveform`` shows what the
time-frequency representation buys. Writes ``representation-comparison.md``.
"""

from __future__ import annotations

from typing import Any

from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked
from pare.evaluation.phase2 import Phase2Results, results_for
from pare.evaluation.scoring import TrialOutcome

NAME = "representation_comparison"


def serialisation_differences(a: list[TrialOutcome], b: list[TrialOutcome]) -> int:
    """Clean trials whose outcome or ranking differs between two runs (matched by sample)."""
    left = {o.trial.sample_id: o for o in a if o.condition == "clean"}
    right = {o.trial.sample_id: o for o in b if o.condition == "clean"}
    return sum(
        1
        for sid in left.keys() & right.keys()
        if (left[sid].outcome, [c[0] for c in left[sid].candidates])
        != (right[sid].outcome, [c[0] for c in right[sid].candidates])
    ) + len(left.keys() ^ right.keys())


def render_md(table: dict[str, Any], differences: int | None) -> str:
    reps = table["representations"]
    lines = [
        "# Representation comparison (Phase 2, research R2-012)",
        "",
        f"Identical trials: `{table['trial_set_sha256']}` ({table['role']} role), same matcher, "
        "frontend and rejection-fitting procedure. Each representation has its own rule, fitted "
        "on the same validation trials.",
        "",
        "| Condition | Source | Metric | n | " + " | ".join(reps) + " |",
        "|---|---|---|---|" + "---|" * len(reps),
    ]
    for row in table["rows"]:
        cells = []
        for value, ci in zip(row["values"], row["ci95_wilson"], strict=True):
            if value is None:
                cells.append("-")
            else:
                cells.append(f"{100 * value:.2f}% [{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]")
        lines.append(
            f"| {row['condition']} | {row['source']} | {row['metric']} | {row['denominator']} | "
            + " | ".join(cells)
            + " |"
        )
    lines += [
        "",
        "Intervals: Wilson 95%. Differences are relative to the first column.",
        "",
        f"Serialisation check (`primary:pxr` vs `ablation:quantized-float`, clean): "
        f"{differences if differences is not None else 'not measured'} trial(s) differ.",
        "",
    ]
    return "\n".join(lines)


def compared(ctx: CollectContext) -> tuple[MetricValue, dict[str, Any]]:
    results = results_for(ctx)
    if results.status != "ok":
        return MetricValue(status="blocked", reason=results.reason), {}
    table, differences = _table(results)
    if table is None:
        return MetricValue(observed=len(results.runs)), {}
    return MetricValue(observed=len(table["representations"])), {
        "representations": table["representations"],
        "serialisation_differences": differences,
    }


def _table(results: Phase2Results) -> tuple[dict[str, Any] | None, int | None]:
    from pare.errors import PareError
    from pare.evaluation.recognition_eval import compare_runs

    dirs = [run.directory for run in results.runs.values()]
    if len(dirs) < 2:
        return None, None
    try:
        # Compare on the clean condition shared by every run.
        table = compare_runs(dirs, conditions_must_match=False)
    except PareError:
        return None, None
    differences = None
    if "primary:pxr" in results.runs and "ablation:quantized-float" in results.runs:
        differences = serialisation_differences(
            results.outcomes("primary:pxr"), results.outcomes("ablation:quantized-float")
        )
    return table, differences


def collect(ctx: CollectContext) -> Evidence:
    results = results_for(ctx)
    if results.status != "ok":
        return blocked(NAME, results.reason or "phase 2 inputs unavailable")
    table, differences = _table(results)
    if table is None:
        return blocked(NAME, "fewer than two comparable representation runs")
    path = ctx.out_dir / "representation-comparison.md"
    path.write_text(render_md(table, differences), encoding="utf-8", newline="\n")
    weaknesses = []
    if differences:
        weaknesses.append(
            f"{differences} trial(s) differ between primary:pxr and ablation:quantized-float"
        )
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={
            "representations_compared": MetricValue(observed=len(table["representations"])),
            "serialisation_differences": MetricValue(
                observed=differences,
                status="ok" if differences is not None else "blocked",
                reason=None if differences is not None else "pxr or quantized-float run missing",
            ),
        },
        evidence=[ctx.rel(path)],
        details={"table": table},
        weaknesses=weaknesses,
    )
