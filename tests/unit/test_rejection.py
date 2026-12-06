"""T034 - rejection rule ``pare-reject-v1`` (research R2-008, data-model §5).

Expected thresholds are computed here from the documented definitions: the 97th percentile uses
linear interpolation between order statistics (``h = (N-1)·q``), and τ_margin is the
(A+1)-th smallest eligible margin where A = floor(0.03·N) − (in-vocabulary trials already not
recognised before the margin test).
"""

from __future__ import annotations

import math
import os
import stat
from pathlib import Path

import pytest

from pare.errors import ConfigError, RecognitionRefused
from pare.recognition.rejection import (
    FitTarget,
    RejectionRule,
    TrialScores,
    fit_rejection,
    freeze_rule,
    load_rule,
    save_rule,
    tradeoff,
)


def _ts(
    sid: str,
    d1: float | None,
    margin: float | None = 1.0,
    *,
    truth: str = "w",
    top: str | None = "w",
    category: str = "invocab",
    status: str = "ok",
    role: str = "validation",
    source: str = "synthetic",
) -> TrialScores:
    return TrialScores(
        sample_id=sid,
        truth=truth,
        category=category,  # type: ignore[arg-type]
        source=source,  # type: ignore[arg-type]
        role=role,  # type: ignore[arg-type]
        status=status,  # type: ignore[arg-type]
        top_word=top,
        d1=d1,
        margin=margin,
    )


def _fit(trials: list[TrialScores]) -> RejectionRule:
    return fit_rejection(
        trials,
        target=FitTarget(),
        matcher_id="pare-dtw-slope2-v1",
        dictionary_sha256="sha256:" + "d" * 64,
        frontend_id="pare-frontend-v1",
        representation="primary:pxr",
        split_id="s",
        fitted_at="2026-12-05",
    )


def _quantile(values: list[float], q: float) -> float:
    xs = sorted(values)
    h = (len(xs) - 1) * q
    lo = math.floor(h)
    return xs[lo] + (h - lo) * (xs[min(lo + 1, len(xs) - 1)] - xs[lo])


def test_tau_distance_is_the_97th_percentile_of_correct_top1_scores() -> None:
    scores = [float(x) for x in range(1, 101)]  # 1..100
    trials = [_ts(f"s{i:03d}", d, margin=5.0) for i, d in enumerate(scores)]
    trials.append(_ts("wrong", 0.5, top="other"))  # misranked: excluded from the percentile
    trials.append(_ts("oov", 0.1, category="oov", truth="__oov__", top="w"))
    rule = _fit(trials)
    # h = 99 * 0.97 = 96.03 -> 97 + 0.03 * (98 - 97) = 97.03
    assert rule.tau_distance == pytest.approx(_quantile(scores, 0.97)) == pytest.approx(97.03)


def test_tau_margin_is_the_largest_margin_keeping_3_percent() -> None:
    # 100 in-vocabulary trials, all within tau_d; margins 0.01, 0.02, ... 1.00.
    trials = [_ts(f"s{i:03d}", 1.0, margin=(i + 1) / 100) for i in range(100)]
    rule = _fit(trials)
    # A = floor(0.03 * 100) - 0 = 3 -> the 4th smallest margin, 0.04 (margins < 0.04: 3 trials).
    assert rule.tau_margin == pytest.approx(0.04)


def test_tau_margin_accounts_for_trials_already_not_recognised() -> None:
    trials = [_ts(f"s{i:03d}", 1.0, margin=(i + 1) / 100) for i in range(98)]
    trials += [_ts("ns", None, None, status="no_speech", top=None)]
    trials += [_ts("short", None, None, status="duration", top=None)]
    rule = _fit(trials)
    # N = 100, base = 2 -> A = 1 -> 2nd smallest margin 0.02.
    assert rule.tau_margin == pytest.approx(0.02)
    assert rule.fit_report["invocab_nonrecognised_rate"] <= 0.03


def test_tau_margin_is_zero_when_the_target_cannot_be_met() -> None:
    trials = [_ts(f"s{i}", 1.0, margin=0.5) for i in range(10)]
    trials += [_ts("ns", None, None, status="no_speech", top=None)]
    rule = _fit(trials)
    assert rule.tau_margin == 0.0
    assert rule.fit_report["target_met"] is False


def test_apply_order_no_speech_duration_distance_margin() -> None:
    rule = _fit([_ts(f"s{i:03d}", 1.0, margin=(i + 1) / 100) for i in range(100)])
    td, tm = rule.tau_distance, rule.tau_margin
    assert tm > 0
    assert rule.decide("no_speech", td * 10, 0.0) == ("rejected", "no_speech")
    assert rule.decide("duration", td * 10, 0.0) == ("rejected", "duration_out_of_range")
    assert rule.decide("ok", td * 1.01, tm / 2) == (
        "rejected",
        "out_of_vocabulary_or_low_similarity",
    )
    assert rule.decide("ok", td, tm / 2) == ("uncertain", "low_margin")
    assert rule.decide("ok", td, tm) == ("recognised", None)
    assert rule.decide("ok", td, None) == ("recognised", None)


def test_fitting_on_test_or_unseen_trials_is_refused() -> None:
    good = [_ts(f"s{i}", 1.0) for i in range(5)]
    for bad in (_ts("t", 1.0, role="test"), _ts("u", 1.0, source="synthetic_unseen")):
        with pytest.raises(RecognitionRefused) as err:
            _fit([*good, bad])
        assert err.value.code == "E-REJECT-SPLIT"


def test_fit_needs_correct_in_vocabulary_trials() -> None:
    with pytest.raises(RecognitionRefused) as err:
        _fit([_ts("oov", 1.0, category="oov", truth="__oov__")])
    assert err.value.code == "E-REJECT-SPLIT"


def test_mismatch_at_apply_time_is_refused() -> None:
    rule = _fit([_ts(f"s{i}", 1.0) for i in range(5)])
    rule.check(
        matcher_id="pare-dtw-slope2-v1",
        dictionary_sha256="sha256:" + "d" * 64,
        frontend_id="pare-frontend-v1",
        representation="primary:pxr",
    )
    for field, value in (
        ("matcher_id", "pare-segmean-v1"),
        ("dictionary_sha256", "sha256:" + "e" * 64),
        ("frontend_id", "other"),
        ("representation", "baseline:waveform"),
    ):
        args = {
            "matcher_id": "pare-dtw-slope2-v1",
            "dictionary_sha256": "sha256:" + "d" * 64,
            "frontend_id": "pare-frontend-v1",
            "representation": "primary:pxr",
            field: value,
        }
        with pytest.raises(RecognitionRefused) as err:
            rule.check(**args)
        assert err.value.code == "E-REJECT-MISMATCH"


def test_trials_hash_is_stable_and_order_independent() -> None:
    trials = [_ts(f"s{i}", float(i + 1)) for i in range(8)]
    a, b = _fit(trials), _fit(list(reversed(trials)))
    assert a.fit_trials_sha256 == b.fit_trials_sha256
    assert a.content_sha256 == b.content_sha256
    c = _fit([*trials[:-1], _ts("s7", 99.0)])
    assert c.fit_trials_sha256 != a.fit_trials_sha256


def test_save_load_and_freeze_read_only(tmp_path: Path) -> None:
    rule = _fit([_ts(f"s{i}", float(i + 1)) for i in range(8)])
    path = tmp_path / "rule.json"
    save_rule(rule, path)
    loaded = load_rule(path)
    assert loaded == rule and loaded.state == "fitted"
    frozen = freeze_rule(path)
    assert frozen.state == "frozen" and frozen.content_sha256 == rule.content_sha256
    assert not os.stat(path).st_mode & stat.S_IWRITE
    with pytest.raises(ConfigError):
        save_rule(rule, path)
    assert load_rule(path).state == "frozen"
    os.chmod(path, stat.S_IREAD | stat.S_IWRITE)  # let pytest clean up


def test_tampered_rule_is_refused(tmp_path: Path) -> None:
    rule = _fit([_ts(f"s{i}", float(i + 1)) for i in range(8)])
    path = tmp_path / "rule.json"
    save_rule(rule, path)
    path.write_text(path.read_text(encoding="utf-8").replace('"tau_margin"', '"tau_margin_x"'))
    with pytest.raises((RecognitionRefused, ConfigError)):
        load_rule(path)


def test_an_edited_threshold_breaks_the_content_hash(tmp_path: Path) -> None:
    """A schema-valid edit (a loosened threshold) is still refused: the hash covers the values."""
    import json

    rule = _fit([_ts(f"s{i}", float(i + 1)) for i in range(8)])
    path = tmp_path / "rule.json"
    save_rule(rule, path)
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["tau_distance"] = doc["tau_distance"] * 2
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ConfigError) as err:
        load_rule(path)
    assert "hash" in err.value.message


@pytest.mark.parametrize(
    ("reason", "status"),
    [("no_speech", "no_speech"), ("duration_out_of_range", "duration"), (None, "ok")],
)
def test_trial_scores_status_follows_the_early_rejection_reason(
    reason: str | None, status: str
) -> None:
    from types import SimpleNamespace

    from pare.recognition.rejection import TrialScores

    trial = SimpleNamespace(
        sample_id="s1", truth="bed", category="invocab", source="synthetic", role="validation"
    )
    cands = [] if reason else [SimpleNamespace(word="bed", distance_norm=3.0)]
    result = SimpleNamespace(reason=reason, candidates=cands, margin=None if reason else 0.4)
    scores = TrialScores.from_result(trial, result)
    assert scores.status == status
    assert scores.top_word == (None if reason else "bed")
    assert scores.d1 == (None if reason else 3.0)


def test_tradeoff_curve_columns_and_monotonicity() -> None:
    trials = [_ts(f"i{i}", float(i + 1), margin=1.0) for i in range(10)]
    trials += [_ts(f"o{i}", float(i + 5), category="oov", truth="__oov__") for i in range(10)]
    rows = tradeoff(trials, tau_margin=0.0)
    assert list(rows[0]) == ["threshold", "unknown_rejection", "invocab_false_rejection"]
    thresholds = [r["threshold"] for r in rows]
    assert thresholds == sorted(thresholds)
    unknown = [r["unknown_rejection"] for r in rows]
    false_rej = [r["invocab_false_rejection"] for r in rows]
    assert unknown == sorted(unknown, reverse=True)
    assert false_rej == sorted(false_rej, reverse=True)
    # At threshold 5: OOV scores 5..14 -> 9 of 10 above -> 0.9; in-vocab 6..10 above -> 0.5.
    at5 = next(r for r in rows if r["threshold"] == 5.0)
    assert (at5["unknown_rejection"], at5["invocab_false_rejection"]) == (0.9, 0.5)
