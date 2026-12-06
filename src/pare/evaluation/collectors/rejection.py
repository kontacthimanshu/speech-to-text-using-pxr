"""SC-203: unknown rejection >= 0.90 and in-vocabulary false rejection <= 0.05 on test, per
source category - synthetic enrolled voices, and human / real noise (contracts/gate-phase2.md).
``synthetic_unseen`` is excluded from SC-203 and reported for INFO."""

from __future__ import annotations

from collections.abc import Sequence

from pare.evaluation.collectors._phase2 import not_recognised, rate_of, select
from pare.evaluation.collectors.base import CollectContext, Evidence, blocked
from pare.evaluation.phase2 import results_for
from pare.evaluation.scoring import TrialOutcome

NAME = "rejection"
HUMAN_UNKNOWN_SOURCES = ("human_cohort", "real_noise")


def evaluate(outcomes: Sequence[TrialOutcome]) -> Evidence:
    syn_unknown = select(outcomes, sources=["synthetic"], unknown=True)
    syn_invocab = select(outcomes, sources=["synthetic"], category="invocab")
    hum_unknown = select(outcomes, sources=HUMAN_UNKNOWN_SOURCES, unknown=True)
    hum_invocab = select(outcomes, sources=["human_cohort"], category="invocab")
    metrics = {
        "unknown_rejection_synthetic": rate_of(
            syn_unknown, not_recognised, empty="no synthetic OOV / non-speech test recordings"
        ),
        "invocab_false_rejection_synthetic": rate_of(
            syn_invocab, not_recognised, empty="no synthetic in-vocabulary test recordings"
        ),
        "unknown_rejection_human": rate_of(
            hum_unknown,
            not_recognised,
            empty="no human OOV or real-noise test recordings (pare corpus segment-noise)",
        ),
        "invocab_false_rejection_human": rate_of(
            hum_invocab,
            not_recognised,
            empty="no human cohort in-vocabulary test recordings (owner item O-2)",
        ),
    }
    by_source: dict[str, dict[str, int]] = {}
    for o in select(outcomes, unknown=True):
        row = by_source.setdefault(o.trial.source, {"n": 0, "not_recognised": 0})
        row["n"] += 1
        row["not_recognised"] += int(not_recognised(o))
    return Evidence(
        collector=NAME, status="ok", metrics=metrics, details={"unknown_by_source": by_source}
    )


def collect(ctx: CollectContext) -> Evidence:
    from pare.evaluation.recognition_eval import as_scores
    from pare.recognition.rejection import tradeoff

    results = results_for(ctx)
    if results.status != "ok":
        return blocked(NAME, results.reason or "phase 2 inputs unavailable")
    evidence = evaluate(results.outcomes())
    rule = results.rules.get("primary:pxr")
    files = []
    primary = results.primary
    if primary is not None:
        (ctx.out_dir / "tradeoff-test.csv").write_bytes(
            (primary.directory / "tradeoff.csv").read_bytes()
        )
        files.append(ctx.rel(ctx.out_dir / "tradeoff-test.csv"))
        evidence.details["operating_point"] = primary.metrics.get("operating_point")
    if rule is not None:
        validation = [
            *results.fit_scores.get("primary:pxr", []),
            *as_scores(results.unseen_validation),
        ]
        rows = ["threshold,unknown_rejection,invocab_false_rejection,population"]
        for label, items in (
            ("enrolled", [s for s in validation if s.source != "synthetic_unseen"]),
            ("unseen", [s for s in validation if s.source == "synthetic_unseen"]),
        ):
            for r in tradeoff(items, tau_margin=rule.tau_margin):
                rows.append(
                    f"{r['threshold']:.6f},{r['unknown_rejection']:.6f},"
                    f"{r['invocab_false_rejection']:.6f},{label}"
                )
        path = ctx.out_dir / "tradeoff-validation.csv"
        path.write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        files.append(ctx.rel(path))
        from pare.evaluation.figures import tradeoff_png

        point = evidence.details.get("operating_point") or {}
        marker = None
        if point.get("unknown_rejection", {}).get("value") is not None:
            marker = {
                "x": point["invocab_false_rejection"]["value"] or 0.0,
                "y": point["unknown_rejection"]["value"],
            }
        if tradeoff_png(path, ctx.out_dir / "tradeoff.png", marker):
            files.append(ctx.rel(ctx.out_dir / "tradeoff.png"))
        else:
            evidence.weaknesses.append("tradeoff.png not rendered: optional extra 'viz' missing")
        evidence.details["rule"] = {
            "tau_distance": rule.tau_distance,
            "tau_margin": rule.tau_margin,
            "content_sha256": rule.content_sha256,
            "fit_report": rule.fit_report,
        }
    evidence.evidence = files
    return evidence
