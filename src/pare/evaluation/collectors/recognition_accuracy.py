"""SC-201 and SC-202: top-1 / top-3 on in-vocabulary test trials, clean, ``primary:pxr``.

Synthetic (enrolled voices) and the human cohort are reported independently. The human part is
BLOCKED while fewer than 3 cohort speakers each cover every word with 3 held-out trials; the
reason names the uncovered speaker-word cells. Unseen-voice synthetic (FR-224) and Speech Commands
(``human_supplementary``) results are reported for INFO criteria.
"""

from __future__ import annotations

import csv
import io
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pare.evaluation.collectors._phase2 import coverage, not_recognised, rate_of, select, top1, top3
from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked
from pare.evaluation.phase2 import results_for
from pare.evaluation.scoring import TrialOutcome

NAME = "recognition_accuracy"
MIN_COHORT_SPEAKERS = 3
MIN_SYNTHETIC_VOICES = 5
MIN_TAKES = 3
MAX_LISTED_CELLS = 20


def _cells_reason(gaps: dict[str, list[str]], covering: list[str], words: Sequence[str]) -> str:
    missing_speakers = MIN_COHORT_SPEAKERS - len(covering)
    cells = [f"{s}/{w}" for s, ws in sorted(gaps.items()) for w in ws]
    listed = ", ".join(cells[:MAX_LISTED_CELLS]) + (" ..." if len(cells) > MAX_LISTED_CELLS else "")
    text = (
        f"human cohort: {len(covering)} of {MIN_COHORT_SPEAKERS} speakers cover all "
        f"{len(words)} words with >= {MIN_TAKES} held-out trials"
    )
    if cells:
        text += f"; uncovered speaker-word cells ({len(cells)}): {listed}"
    if missing_speakers > len(gaps):
        text += f"; {missing_speakers - len(gaps)} more speaker(s) x all words not recorded"
    return text + " (owner item O-2, docs/recording-guide.md)"


def confusion_csv(items: Sequence[TrialOutcome]) -> str:
    counts = Counter((o.trial.truth, o.top_word or "-") for o in items)
    truths = sorted({t for t, _ in counts})
    preds = sorted({p for _, p in counts})
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["truth \\ top1", *preds])
    for t in truths:
        w.writerow([t, *(counts[(t, p)] for p in preds)])
    return buf.getvalue()


def evaluate(outcomes: Sequence[TrialOutcome], words: Sequence[str]) -> Evidence:
    """Pure function over test outcomes (any condition; only ``clean`` is used)."""
    syn = select(outcomes, sources=["synthetic"], category="invocab")
    voices, voice_gaps = coverage(syn, words, MIN_TAKES)
    cohort = select(outcomes, sources=["human_cohort"], category="invocab")
    speakers, gaps = coverage(cohort, words, MIN_TAKES)
    metrics: dict[str, MetricValue] = {
        "top1_synthetic": rate_of(syn, top1, empty="no synthetic test recordings"),
        "top3_synthetic": rate_of(syn, top3, empty="no synthetic test recordings"),
        "synthetic_voices_covering": (
            MetricValue(observed=len(voices))
            if syn
            else MetricValue(status="blocked", reason="no synthetic test recordings")
        ),
    }
    if len(speakers) < MIN_COHORT_SPEAKERS:
        reason = _cells_reason(gaps, speakers, words)
        metrics["top1_human_cohort"] = MetricValue(status="blocked", reason=reason)
        metrics["top3_human_cohort"] = MetricValue(status="blocked", reason=reason)
    else:
        metrics["top1_human_cohort"] = rate_of(cohort, top1)
        metrics["top3_human_cohort"] = rate_of(cohort, top3)
    unseen = select(outcomes, sources=["synthetic_unseen"], category="invocab")
    unseen_unknown = select(outcomes, sources=["synthetic_unseen"], unknown=True)
    supp = select(outcomes, sources=["human_supplementary"], category="invocab")
    none = "no recordings"
    metrics["top1_synthetic_unseen"] = rate_of(unseen, top1, empty=none)
    metrics["top3_synthetic_unseen"] = rate_of(unseen, top3, empty=none)
    metrics["unknown_rejection_synthetic_unseen"] = rate_of(
        unseen_unknown, not_recognised, empty=none
    )
    metrics["top1_human_supplementary"] = rate_of(supp, top1, empty=none)
    per_word: dict[str, Any] = {}
    for word in sorted({o.trial.truth for o in supp}):
        items = [o for o in supp if o.trial.truth == word]
        per_word[word] = {"n": len(items), "top1": round(sum(map(top1, items)) / len(items), 6)}
    details: dict[str, Any] = {
        "synthetic_voices_covering": voices,
        "synthetic_voice_gaps": voice_gaps,
        "cohort_speakers_covering": speakers,
        "cohort_gaps": gaps,
        "human_supplementary_per_word": per_word,
        "recognised_and_correct_synthetic": rate_of(
            syn, lambda o: o.outcome == "recognised" and top1(o)
        ).model_dump(),
    }
    return Evidence(collector=NAME, status="ok", metrics=metrics, details=details)


def collect(ctx: CollectContext) -> Evidence:
    results = results_for(ctx)
    if results.status != "ok" or results.vocabulary is None:
        return blocked(NAME, results.reason or "phase 2 inputs unavailable")
    outcomes = results.outcomes()
    evidence = evaluate(outcomes, results.vocabulary.word_ids)
    files = []
    for label, sources in (("synthetic", ["synthetic"]), ("human", ["human_cohort"])):
        items = select(outcomes, sources=sources, category="invocab")
        path = ctx.out_dir / f"confusion-{label}.csv"
        path.write_text(confusion_csv(items), encoding="utf-8", newline="\n")
        files.append(ctx.rel(path))
    primary = results.primary
    if primary is not None:
        per = primary.directory / "per_speaker.csv"
        (ctx.out_dir / "per-speaker.csv").write_bytes(per.read_bytes())
        files.append(ctx.rel(ctx.out_dir / "per-speaker.csv"))
    from pare.evaluation.figures import alignment_examples

    figures, weaknesses = alignment_examples(results, ctx.out_dir)
    files += [ctx.rel(Path(f)) for f in figures]
    evidence.weaknesses += weaknesses
    evidence.evidence = files
    evidence.details["pin"] = results.pin.label if results.pin else None
    evidence.details["top_confusions"] = top_confusions(outcomes)
    if primary is not None:
        evidence.details["per_speaker"] = per_speaker_summary(primary.directory / "per_speaker.csv")
    return evidence


def top_confusions(outcomes: Sequence[TrialOutcome], n: int = 15) -> list[dict[str, Any]]:
    """Most frequent off-diagonal (truth, top-1) pairs, clean in-vocabulary, by source."""
    counts = Counter(
        (o.trial.source, o.trial.truth, o.top_word or "-")
        for o in select(outcomes, category="invocab")
        if o.top_word != o.trial.truth
    )
    return [
        {"source": src, "truth": t, "top1": p, "count": c}
        for (src, t, p), c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
    ]


def per_speaker_summary(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as fh:
        return [r for r in csv.DictReader(fh) if r["condition"] == "clean"]
