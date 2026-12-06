"""Rejection rule ``pare-reject-v1`` (research R2-008, data-model §5).

Applied in order: no speech, duration, distance (``d1 > tau_distance``), margin
(``(d2 - d1) / d1 < tau_margin``). Fitted on validation-role trials of the enrolled voices only:
``tau_distance`` is the 97th percentile (linear interpolation, ``h = (N - 1) q``) of the top-1
distances of correctly ranked in-vocabulary trials; ``tau_margin`` is then the largest margin
keeping the in-vocabulary non-recognised rate at most 3%. States: ``fitted`` -> ``frozen``; a frozen
rule file is read-only.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import stat
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from pare.errors import ConfigError, RecognitionRefused
from pare.evaluation.trials import Category

RULE_ID = "pare-reject-v1"
Status = Literal["ok", "no_speech", "duration"]
Source = Literal[
    "synthetic", "synthetic_unseen", "human_cohort", "human_supplementary", "real_noise"
]
Decision = tuple[
    Literal["recognised", "uncertain", "rejected"],
    Literal[
        "no_speech", "duration_out_of_range", "out_of_vocabulary_or_low_similarity", "low_margin"
    ]
    | None,
]


@dataclass(frozen=True)
class FitTarget:
    distance_quantile: float = 0.97
    max_invocab_nonrecognised: float = 0.03


@dataclass(frozen=True)
class TrialScores:
    """One trial's scores as the recognition path produced them (the input of fitting)."""

    sample_id: str
    truth: str
    category: Category
    source: Source
    role: str
    status: Status
    top_word: str | None
    d1: float | None
    margin: float | None

    @classmethod
    def from_result(cls, trial: Any, result: Any) -> TrialScores:
        """Build from an ``evaluation.trials.Trial`` and its ``RecognitionResult``."""
        status: Status = "ok"
        if result.reason == "no_speech":
            status = "no_speech"
        elif result.reason == "duration_out_of_range":
            status = "duration"
        top = result.candidates[0] if result.candidates else None
        return cls(
            sample_id=trial.sample_id,
            truth=trial.truth,
            category=trial.category,
            source=trial.source,
            role=trial.role,
            status=status,
            top_word=None if top is None else top.word,
            d1=None if top is None else top.distance_norm,
            margin=result.margin,
        )


class RejectionRule(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str = RULE_ID
    state: Literal["fitted", "frozen"] = "fitted"
    matcher_id: str
    dictionary_sha256: str
    frontend_id: str
    representation: str
    tau_distance: float
    tau_margin: float
    fit_target: dict[str, float]
    fit_split_id: str
    fit_trials_sha256: str
    fitted_at: str
    fit_report: dict[str, Any]
    content_sha256: str = ""

    def decide(self, status: str, d1: float | None, margin: float | None) -> Decision:
        if status == "no_speech":
            return "rejected", "no_speech"
        if status != "ok" or d1 is None:
            return "rejected", "duration_out_of_range"
        if d1 > self.tau_distance:
            return "rejected", "out_of_vocabulary_or_low_similarity"
        if margin is not None and (margin <= 0.0 or margin < self.tau_margin):
            # An exact tie at the top is never resolved by a forced choice.
            return "uncertain", "low_margin"
        return "recognised", None

    def check(
        self, *, matcher_id: str, dictionary_sha256: str, frontend_id: str, representation: str
    ) -> None:
        found = {
            "matcher_id": matcher_id,
            "dictionary_sha256": dictionary_sha256,
            "frontend_id": frontend_id,
            "representation": representation,
        }
        for key, value in found.items():
            if getattr(self, key) != value:
                raise RecognitionRefused(
                    "E-REJECT-MISMATCH",
                    "rejection rule was fitted for another setup",
                    field=key,
                    found=value,
                    required=getattr(self, key),
                )

    def computed_sha256(self) -> str:
        body = self.model_dump(mode="json", exclude={"content_sha256", "state"})
        return _sha(body)


def _sha(obj: Any) -> str:
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def trials_sha256(trials: Iterable[TrialScores]) -> str:
    rows = sorted((asdict(t) for t in trials), key=lambda r: r["sample_id"])
    return _sha(rows)


def quantile(values: Sequence[float], q: float) -> float:
    xs = sorted(values)
    h = (len(xs) - 1) * q
    lo = math.floor(h)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (h - lo) * (xs[hi] - xs[lo])


def _check_fit_trials(trials: Sequence[TrialScores]) -> None:
    for t in trials:
        if t.role != "validation" or t.source == "synthetic_unseen":
            raise RecognitionRefused(
                "E-REJECT-SPLIT",
                "rejection fitting may use only validation trials of enrolled voices",
                field=t.sample_id,
                found=f"{t.role}/{t.source}",
                required="validation, not synthetic_unseen",
            )


def fit_rejection(
    trials: Sequence[TrialScores],
    *,
    target: FitTarget,
    matcher_id: str,
    dictionary_sha256: str,
    frontend_id: str,
    representation: str,
    split_id: str,
    fitted_at: str,
) -> RejectionRule:
    _check_fit_trials(trials)
    invocab = [t for t in trials if t.category == "invocab"]
    correct = [
        t.d1 for t in invocab if t.status == "ok" and t.d1 is not None and t.top_word == t.truth
    ]
    if not correct:
        raise RecognitionRefused(
            "E-REJECT-SPLIT",
            "no correctly ranked in-vocabulary validation trials to fit on",
            found=len(trials),
        )
    tau_d = quantile(correct, target.distance_quantile)
    n = len(invocab)
    passing = [t for t in invocab if t.status == "ok" and t.d1 is not None and t.d1 <= tau_d]
    base = n - len(passing)
    allowance = math.floor(target.max_invocab_nonrecognised * n) - base
    ties = sum(1 for t in passing if t.margin is not None and t.margin <= 0.0)
    base += ties
    allowance -= ties
    margins = sorted(t.margin for t in passing if t.margin is not None and t.margin > 0.0)
    usable = allowance >= 0 and bool(margins)
    tau_m = margins[min(allowance, len(margins) - 1)] if usable else 0.0
    lost = sum(1 for m in margins if m < tau_m)
    rate = (base + lost) / n if n else 0.0
    unknown = [t for t in trials if t.category != "invocab"]
    report = {
        "n_trials": len(trials),
        "n_invocab": n,
        "n_correct_top1": len(correct),
        "n_unknown": len(unknown),
        "invocab_nonrecognised_rate": rate,
        "target_met": rate <= target.max_invocab_nonrecognised,
        "unknown_rejection_rate": _unknown_rejection(unknown, tau_d, tau_m),
    }
    rule = RejectionRule(
        matcher_id=matcher_id,
        dictionary_sha256=dictionary_sha256,
        frontend_id=frontend_id,
        representation=representation,
        tau_distance=tau_d,
        tau_margin=tau_m,
        fit_target=asdict(target),
        fit_split_id=split_id,
        fit_trials_sha256=trials_sha256(trials),
        fitted_at=fitted_at,
        fit_report=report,
    )
    return rule.model_copy(update={"content_sha256": rule.computed_sha256()})


def _not_recognised(t: TrialScores, tau_d: float, tau_m: float) -> bool:
    if t.status != "ok" or t.d1 is None or t.d1 > tau_d:
        return True
    return t.margin is not None and (t.margin <= 0.0 or t.margin < tau_m)


def _unknown_rejection(unknown: Sequence[TrialScores], tau_d: float, tau_m: float) -> float | None:
    if not unknown:
        return None
    return sum(_not_recognised(t, tau_d, tau_m) for t in unknown) / len(unknown)


def tradeoff(trials: Sequence[TrialScores], *, tau_margin: float) -> list[dict[str, float]]:
    """Unknown rejection and in-vocabulary false rejection for every candidate ``tau_distance``."""
    invocab = [t for t in trials if t.category == "invocab"]
    unknown = [t for t in trials if t.category != "invocab"]
    thresholds = sorted({t.d1 for t in trials if t.status == "ok" and t.d1 is not None})
    rows = []
    for th in thresholds:
        rows.append(
            {
                "threshold": th,
                "unknown_rejection": (
                    sum(_not_recognised(t, th, tau_margin) for t in unknown) / len(unknown)
                    if unknown
                    else math.nan
                ),
                "invocab_false_rejection": (
                    sum(_not_recognised(t, th, tau_margin) for t in invocab) / len(invocab)
                    if invocab
                    else math.nan
                ),
            }
        )
    return rows


def _dump(rule: RejectionRule) -> str:
    return json.dumps(rule.model_dump(mode="json"), sort_keys=True, indent=2) + "\n"


def save_rule(rule: RejectionRule, path: Path | str) -> Path:
    target = Path(path)
    if target.exists() and (not os.access(target, os.W_OK) or load_rule(target).state == "frozen"):
        raise ConfigError(
            "E-CONFIG-INVALID",
            "a frozen rejection rule cannot be overwritten; fit a new rule id",
            field=str(target.name),
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_dump(rule), encoding="utf-8", newline="\n")
    return target


def load_rule(path: Path | str) -> RejectionRule:
    target = Path(path)
    try:
        rule = RejectionRule.model_validate_json(target.read_text(encoding="utf-8"))
    except (ValidationError, ValueError) as exc:
        raise ConfigError(
            "E-CONFIG-INVALID", "rejection rule file invalid", field=target.name
        ) from exc
    if rule.content_sha256 != rule.computed_sha256():
        raise ConfigError(
            "E-CONFIG-INVALID",
            "rejection rule content hash mismatch",
            field=target.name,
            found=rule.computed_sha256(),
            required=rule.content_sha256,
        )
    return rule


def freeze_rule(path: Path | str) -> RejectionRule:
    """Mark the rule ``frozen`` and make its file read-only (idempotent)."""
    target = Path(path)
    rule = load_rule(target)
    if rule.state == "frozen":
        return rule
    frozen = rule.model_copy(update={"state": "frozen"})
    target.write_text(_dump(frozen), encoding="utf-8", newline="\n")
    os.chmod(target, stat.S_IREAD)
    return frozen
