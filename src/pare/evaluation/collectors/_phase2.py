"""Shared helpers of the Phase 2 collectors (contracts/gate-phase2.md)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence

from pare.evaluation.collectors.base import MetricValue
from pare.evaluation.scoring import TrialOutcome

Pred = Callable[[TrialOutcome], bool]


def select(
    outcomes: Iterable[TrialOutcome],
    *,
    sources: Sequence[str] | None = None,
    category: str | None = None,
    unknown: bool = False,
    condition: str | None = "clean",
) -> list[TrialOutcome]:
    """Filter by source, category (``invocab``) or ``unknown`` (OOV + non-speech), condition."""
    out = []
    for o in outcomes:
        if condition is not None and o.condition != condition:
            continue
        if sources is not None and o.trial.source not in sources:
            continue
        if category is not None and o.trial.category != category:
            continue
        if unknown and o.trial.category == "invocab":
            continue
        out.append(o)
    return out


def rate_of(items: Sequence[TrialOutcome], hit: Pred, *, empty: str | None = None) -> MetricValue:
    """A rate; with no items, ``blocked`` (recordings absent) carrying ``empty`` as reason."""
    if not items:
        return MetricValue(status="blocked", reason=empty or "no trials")
    n = sum(1 for o in items if hit(o))
    return MetricValue(observed=round(n / len(items), 6), numerator=n, denominator=len(items))


def top1(o: TrialOutcome) -> bool:
    return o.top_word == o.trial.truth


def top3(o: TrialOutcome) -> bool:
    return o.trial.truth in [c[0] for c in o.candidates[:3]]


def not_recognised(o: TrialOutcome) -> bool:
    return o.outcome != "recognised"


def coverage(
    items: Sequence[TrialOutcome], words: Sequence[str], min_takes: int
) -> tuple[list[str], dict[str, list[str]]]:
    """Speakers covering every word with ``min_takes`` trials, and each other speaker's
    uncovered words."""
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for o in items:
        counts[o.trial.speaker][o.trial.truth] += 1
    covering, gaps = [], {}
    for speaker in sorted(counts):
        missing = [w for w in words if counts[speaker][w] < min_takes]
        if missing:
            gaps[speaker] = missing
        else:
            covering.append(speaker)
    return covering, gaps
