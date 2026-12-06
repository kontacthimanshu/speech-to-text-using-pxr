"""Phase 2 report figures (contracts/gate-phase2.md): six DTW alignment examples - 3 correct,
2 confusions, 1 rejection - as JSON (always) and PNG (with the optional ``viz`` extra), and the
validation rejection trade-off curve as PNG. Display only: no figure feeds any metric."""

from __future__ import annotations

import csv
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pare.evaluation.scoring import TrialOutcome

KINDS = (("correct", 3), ("confusion", 2), ("rejection", 1))


def has_matplotlib() -> bool:
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        return False
    return True


def pick_examples(outcomes: Sequence[TrialOutcome]) -> list[tuple[str, TrialOutcome]]:
    """Deterministic choice (by sample id) among clean ``primary:pxr`` test outcomes."""
    clean = sorted(
        (o for o in outcomes if o.condition == "clean" and o.candidates),
        key=lambda o: o.trial.sample_id,
    )
    pools = {
        "correct": [o for o in clean if o.outcome == "recognised" and o.top_word == o.trial.truth],
        "confusion": [
            o for o in clean if o.trial.category == "invocab" and o.top_word != o.trial.truth
        ],
        "rejection": [o for o in clean if o.outcome == "rejected"],
    }
    return [(kind, o) for kind, n in KINDS for o in pools[kind][:n]]


def alignment_examples(results: Any, out_dir: Path) -> tuple[list[str], list[str]]:
    """Write ``alignments/<n>-<kind>.json`` (+ ``.png``); returns (files, weaknesses)."""
    from pare.corpus.pxr_store import CorpusPxr
    from pare.matching.base import prepare_dictionary
    from pare.matching.frontend import prepare
    from pare.matching.registry import get_matcher
    from pare.recognition import recognise

    target = out_dir / "alignments"
    target.mkdir(parents=True, exist_ok=True)
    pxr = CorpusPxr(results.store.data_root)
    prepared = prepare_dictionary(results.dictionary)
    files: list[str] = []
    weaknesses: list[str] = []
    examples = pick_examples(results.outcomes())
    counts = {kind: sum(1 for k, _ in examples if k == kind) for kind, _ in KINDS}
    for kind, wanted in KINDS:
        if counts[kind] < wanted:
            weaknesses.append(f"alignment examples: only {counts[kind]} of {wanted} '{kind}'")
    png = has_matplotlib()
    if not png:
        weaknesses.append("alignment PNGs not rendered: optional extra 'viz' not installed")
    for n, (kind, o) in enumerate(examples, 1):
        sample = results.store.get_sample(o.trial.sample_id)
        result = recognise(
            pxr.pxr_path(sample),
            results.dictionary,
            sidecar=pxr.sidecar_path(sample),
            matcher=get_matcher(results.pin.matcher),
            rule=results.rules.get("primary:pxr"),
            cfg=results.cfg,
        )
        stem = target / f"{n}-{kind}"
        doc = {
            "kind": kind,
            "truth": o.trial.truth,
            "sample_id": o.trial.sample_id,
            "result": json.loads(result.to_json()),
        }
        stem.with_suffix(".json").write_text(
            json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
        files.append(stem.with_suffix(".json").as_posix())
        if png and result.alignment is not None and result.candidates:
            from pare.viz.alignment import render_alignment

            query = prepare(pxr.read(sample))
            best = result.candidates[0]
            render_alignment(
                query.features,
                prepared.utterance(best.best_template_id).features,
                result.alignment.pairs,
                stem.with_suffix(".png"),
                title=f"{kind}: truth {o.trial.truth}, top-1 {best.word} ({best.best_template_id})",
            )
            files.append(stem.with_suffix(".png").as_posix())
    return files, weaknesses


def tradeoff_png(csv_path: Path, out: Path, operating: dict[str, Any] | None) -> bool:
    """Unknown rejection vs in-vocabulary false rejection, per population; ``False`` if the
    ``viz`` extra is missing."""
    if not has_matplotlib():
        return False
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    series: dict[str, tuple[list[float], list[float]]] = {}
    with csv_path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            xs, ys = series.setdefault(row.get("population") or "validation", ([], []))
            xs.append(float(row["invocab_false_rejection"]))
            ys.append(float(row["unknown_rejection"]))
    fig, ax = plt.subplots(figsize=(6, 4.5))
    for label, (xs, ys) in sorted(series.items()):
        ax.plot(xs, ys, marker=".", linewidth=1, label=f"validation ({label})")
    if operating:
        ax.scatter(
            [operating["x"]], [operating["y"]], color="red", zorder=3, label="frozen rule on test"
        )
    ax.set_xlabel("in-vocabulary false rejection")
    ax.set_ylabel("unknown rejection")
    ax.set_title("Rejection trade-off over tau_distance (tau_margin fixed)", fontsize=9)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out, format="png", dpi=100)
    plt.close(fig)
    return True
