"""Score a frozen split's trials through ``recognise`` and fit the rejection rule (T039, R2-008)."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence

from pare.config.schemas import ProjectConfig
from pare.corpus.registry import CorpusStore
from pare.dictionary.format import LoadedDictionary
from pare.evaluation.trials import Role, Trial, build_trials, fitting_trials
from pare.matching.base import Matcher
from pare.matching.frontend import DEFAULT_FRONTEND, FrontendConfig
from pare.recognition.rejection import (
    FitTarget,
    RejectionRule,
    TrialScores,
    fit_rejection,
)
from pare.recognition.service import REPRESENTATION
from pare.vocabulary.model import Vocabulary


def score_trials(
    trials: Sequence[Trial],
    store: CorpusStore,
    dictionary: LoadedDictionary,
    *,
    matcher: Matcher,
    cfg: ProjectConfig,
    frontend: FrontendConfig = DEFAULT_FRONTEND,
    rule: RejectionRule | None = None,
    representation: str = REPRESENTATION,
    jobs: int = 1,
) -> list[TrialScores]:
    """Each trial through the representation's recognition path (no rule: raw scores)."""
    from pare.evaluation.scoring import score_many

    del frontend  # the shared scorer uses the declared frontend
    outcomes = score_many(
        [(t, "clean") for t in trials],
        representation=representation,
        store=store,
        dictionary=dictionary,
        matcher=matcher,
        cfg=cfg,
        rule=rule,
        jobs=jobs,
    )
    return [
        TrialScores(
            sample_id=o.trial.sample_id,
            truth=o.trial.truth,
            category=o.trial.category,
            source=o.trial.source,
            role=o.trial.role,
            status=o.status,  # type: ignore[arg-type]
            top_word=o.top_word,
            d1=o.d1,
            margin=o.margin,
        )
        for o in outcomes
    ]


def fit_on_split(
    split_id: str,
    store: CorpusStore,
    vocabulary: Vocabulary,
    dictionary: LoadedDictionary,
    *,
    matcher: Matcher,
    cfg: ProjectConfig,
    role: Role = "validation",
    target: FitTarget | None = None,
    frontend: FrontendConfig = DEFAULT_FRONTEND,
    fitted_at: str | None = None,
    representation: str = REPRESENTATION,
    jobs: int = 1,
) -> tuple[RejectionRule, list[TrialScores]]:
    """Fit on the eligible trials of ``role`` (any non-validation trial is refused by the fit)."""
    trials = build_trials(split_id, role, store, vocabulary)
    eligible = fitting_trials(trials) if role == "validation" else trials
    scores = score_trials(
        eligible,
        store,
        dictionary,
        matcher=matcher,
        cfg=cfg,
        frontend=frontend,
        representation=representation,
        jobs=jobs,
    )
    rule = fit_rejection(
        scores,
        target=target or FitTarget(),
        matcher_id=matcher.matcher_id,
        dictionary_sha256=dictionary.header.content_sha256,
        frontend_id=frontend.frontend_id,
        representation=representation,
        split_id=split_id,
        fitted_at=fitted_at or dt.date.today().isoformat(),
    )
    return rule, scores
