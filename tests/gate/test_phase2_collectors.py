"""T071 - Phase 2 collectors on synthetic evidence, evaluated against configs/gates/phase2.toml:
PASS, FAIL and BLOCKED cases, the denominator rule, uncovered cohort cells, INFO criteria."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pare.evaluation.collectors import (
    dictionary_reproducibility,
    recognition_accuracy,
    recognition_latency,
    recognition_trace,
    rejection,
    representation_comparison,
    robustness,
)
from pare.evaluation.collectors.base import Evidence
from pare.evaluation.gate import evaluate
from pare.evaluation.phase2 import CorpusPin, prepare
from pare.evaluation.report_schema import GateDefinition, load_gate
from pare.evaluation.scoring import TrialOutcome
from pare.evaluation.trials import Trial

ROOT = Path(__file__).resolve().parents[2]
WORDS = [f"w{i:02d}" for i in range(50)]
_N = [0]


def _gate() -> GateDefinition:
    gate, _ = load_gate(ROOT / "configs" / "gates" / "phase2.toml", ROOT)
    return gate


def status(evidence: Evidence, cid: str) -> tuple[str, str | None]:
    gate = _gate()
    crit = next(c for c in gate.criteria if c.id == cid)
    sub = gate.model_copy(update={"criteria": [crit]})
    result = evaluate(sub, {crit.evidence: evidence}, {})[0]
    return result.status, result.reason


def o(
    truth: str,
    *,
    source: str = "synthetic",
    speaker: str = "v0",
    correct: bool = True,
    outcome: str | None = None,
    condition: str = "clean",
    opened: tuple[str, ...] = (),
    complete: bool | None = True,
    sid: str | None = None,
) -> TrialOutcome:
    _N[0] += 1
    category = (
        "invocab" if not truth.startswith("__") else ("oov" if truth == "__oov__" else "nonspeech")
    )
    trial = Trial(
        sample_id=sid or f"s{_N[0]:06d}",
        truth=truth,
        category=category,
        source=source,
        speaker=speaker,
        role="test",
    )  # type: ignore[arg-type]
    top = truth if correct else "zz"
    cands = (
        ()
        if category == "nonspeech"
        else ((top, 1.0, "t"), ("yy", 2.0, "t"), (truth if not correct else "xx", 3.0, "t"))
    )
    if outcome is None:
        outcome = "recognised" if category == "invocab" else "rejected"
    return TrialOutcome(
        trial,
        condition,
        "ok",
        outcome,
        None if outcome == "recognised" else "out_of_vocabulary_or_low_similarity",
        cands,
        1.0,
        5.0,
        opened,
        complete=complete,
    )


def grid(
    source: str,
    speakers: int,
    takes: int = 3,
    wrong: int = 0,
    words: list[str] = WORDS,
    prefix: str = "v",
) -> list[TrialOutcome]:
    out = []
    for s in range(speakers):
        for w in words:
            for _ in range(takes):
                out.append(o(w, source=source, speaker=f"{prefix}{s}"))
    for i in range(wrong):
        out[i] = o(out[i].trial.truth, source=source, speaker=out[i].trial.speaker, correct=False)
    return out


# --- recognition_accuracy -----------------------------------------------------------------------


def test_synthetic_pass_and_human_blocked_names_cells() -> None:
    cohort = grid("human_cohort", 2, prefix="spk")
    cohort = [x for x in cohort if not (x.trial.speaker == "spk1" and x.trial.truth == "w07")]
    ev = recognition_accuracy.evaluate(grid("synthetic", 5), WORDS)
    assert status(ev, "SC-201-synthetic")[0] == "PASS"
    ev = recognition_accuracy.evaluate([*grid("synthetic", 5), *cohort], WORDS)
    st, reason = status(ev, "SC-201-human")
    assert st == "BLOCKED"
    assert "1 of 3 speakers" in (reason or "") and "spk1/w07" in (reason or "")
    assert "1 more speaker(s)" in (reason or "")
    assert status(ev, "SC-202")[0] == "BLOCKED"


def test_human_cohort_pass_and_fail() -> None:
    good = recognition_accuracy.evaluate(grid("human_cohort", 3, prefix="spk"), WORDS)
    assert status(good, "SC-201-human")[0] == "PASS"
    bad = recognition_accuracy.evaluate(grid("human_cohort", 3, wrong=30, prefix="spk"), WORDS)
    assert status(bad, "SC-201-human")[0] == "FAIL"  # 420/450 = 0.933


def test_denominator_rule_below_minimum_is_fail_not_pass() -> None:
    ev = recognition_accuracy.evaluate(grid("synthetic", 4), WORDS)  # 600 trials, all correct
    st, reason = status(ev, "SC-201-synthetic")
    assert st == "FAIL" and "min_denominator" in (reason or "")


def test_no_synthetic_recordings_is_blocked() -> None:
    ev = recognition_accuracy.evaluate([], WORDS)
    assert status(ev, "SC-201-synthetic")[0] == "BLOCKED"


def test_unseen_and_supplementary_are_info() -> None:
    items = [
        *grid("synthetic", 5),
        *grid("synthetic_unseen", 2, wrong=100, prefix="u"),
        *grid("human_supplementary", 3, words=WORDS[:35], prefix="sc"),
    ]
    ev = recognition_accuracy.evaluate(items, WORDS)
    st, reason = status(ev, "FR-224-unseen-voices")
    assert st == "INFO" and "would be FAIL" in (reason or "")
    assert status(ev, "SC-201-supplementary") == ("INFO", "non-gating (would be PASS)")
    assert len(ev.details["human_supplementary_per_word"]) == 35


# --- rejection ----------------------------------------------------------------------------------


def _unknown(source: str, n: int, accepted: int = 0) -> list[TrialOutcome]:
    out = [
        o("__oov__" if i % 2 else "__nonspeech__", source=source, speaker=f"x{i % 7}")
        for i in range(n)
    ]
    for i in range(accepted):
        out[i] = o(out[i].trial.truth, source=source, speaker="x0", outcome="recognised")
    return out


def test_rejection_blocked_without_human_category() -> None:
    ev = rejection.evaluate([*grid("synthetic", 5), *_unknown("synthetic", 200)])
    st, reason = status(ev, "SC-203")
    assert st == "BLOCKED" and "unknown_rejection_human" in (reason or "")


def test_rejection_pass_fail_and_undercount() -> None:
    base = [*grid("synthetic", 5), *grid("human_cohort", 3, prefix="spk")]
    ok = rejection.evaluate([*base, *_unknown("synthetic", 200), *_unknown("real_noise", 200)])
    assert status(ok, "SC-203")[0] == "PASS"
    leaky = rejection.evaluate(
        [*base, *_unknown("synthetic", 200, accepted=21), *_unknown("real_noise", 200)]
    )
    assert status(leaky, "SC-203")[0] == "FAIL"  # 179/200 < 0.90
    few = rejection.evaluate([*base, *_unknown("synthetic", 150), *_unknown("real_noise", 200)])
    st, reason = status(few, "SC-203")
    assert st == "FAIL" and "min_denominator 200" in (reason or "")


def test_unseen_voices_never_count_for_sc203() -> None:
    ev = rejection.evaluate([*_unknown("synthetic_unseen", 300)])
    assert ev.metrics["unknown_rejection_synthetic"].status == "blocked"


# --- robustness ---------------------------------------------------------------------------------


def test_robustness_crash_fails_and_absence_blocks() -> None:
    noise = [o("__nonspeech__", condition=c) for c in ("clean", "white10db") for _ in range(5)]
    words = [o("w01", condition=c) for c in ("clean", "white10db")]
    ok = robustness.evaluate([*noise, *words], ["clean", "white10db"])
    assert status(ok, "SC-204")[0] == "PASS"
    crashed = [*noise, *words, o("__nonspeech__", outcome="error", condition="white10db")]
    assert status(robustness.evaluate(crashed, ["clean", "white10db"]), "SC-204")[0] == "FAIL"
    assert status(robustness.evaluate(words, ["clean"]), "SC-204")[0] == "BLOCKED"
    missing_noise = robustness.evaluate([*noise, words[0]], ["clean", "white10db"])
    assert status(missing_noise, "SC-204")[0] == "FAIL"  # noise accuracy not reported


# --- representation comparison ------------------------------------------------------------------


def test_serialisation_differences_and_info() -> None:
    a = [o("w01", sid="a"), o("w02", sid="b")]
    b = [o("w01", sid="a"), o("w02", sid="b", correct=False)]
    assert representation_comparison.serialisation_differences(a, a) == 0
    assert representation_comparison.serialisation_differences(a, b) == 1
    assert representation_comparison.serialisation_differences(a, b[:1]) == 1


# --- dictionary reproducibility -----------------------------------------------------------------


def _builds(same: bool) -> list[dict[str, Any]]:
    return [
        {"content_sha256": "sha256:a", "files_sha256": "sha256:f"},
        {"content_sha256": "sha256:a" if same else "sha256:b", "files_sha256": "sha256:f"},
    ]


def test_reproducibility_pass_fail_and_undercount() -> None:
    rep = [{"sample_id": f"s{i}", "identical": True} for i in range(20)]
    assert status(dictionary_reproducibility.evaluate(_builds(True), rep), "SC-207")[0] == "PASS"
    assert status(dictionary_reproducibility.evaluate(_builds(False), rep), "SC-207")[0] == "FAIL"
    st, _ = status(dictionary_reproducibility.evaluate(_builds(True), rep[:19]), "SC-207")
    assert st == "FAIL"
    flip = [*rep[:19], {"sample_id": "x", "identical": False}]
    assert status(dictionary_reproducibility.evaluate(_builds(True), flip), "SC-207")[0] == "FAIL"


# --- recognition trace --------------------------------------------------------------------------


def test_trace_and_completeness() -> None:
    wav = {"a": "sha256:aa", "b": "sha256:bb"}
    good = [
        o("w01", sid="a", opened=("aa.pxr", "aa.pxr.meta.json")),
        o("w02", sid="b", opened=("bb.pxr", "bb.pxr.meta.json")),
    ]
    offline = {"passed": True}
    ev, trace = recognition_trace.evaluate(good, wav, offline=offline, builds=_builds(True))
    assert status(ev, "SC-208")[0] == "PASS" and status(ev, "SC-205")[0] == "PASS"
    assert all(t["only_pxr_and_sidecar"] for t in trace)
    leaky = [good[0], o("w02", sid="b", opened=("bb.pxr", "bb.pxr.meta.json", "bb.wav"))]
    ev, _ = recognition_trace.evaluate(leaky, wav, offline=offline, builds=_builds(True))
    assert status(ev, "SC-208")[0] == "FAIL"
    incomplete = [good[0], o("w02", sid="b", opened=good[1].opened, complete=False)]
    ev, _ = recognition_trace.evaluate(incomplete, wav, offline=offline, builds=_builds(True))
    assert status(ev, "SC-205")[0] == "FAIL"
    ev, _ = recognition_trace.evaluate(good, wav, offline={"passed": False}, builds=_builds(True))
    assert status(ev, "SC-205")[0] == "FAIL"


# --- recognition latency (SC-206, non-gating) ---------------------------------------------------


def test_latency_is_info() -> None:
    data = {"runs": 100, "summary": {"latency_ms_p50": 900.0, "latency_ms_p95": 1500.0}}
    assert status(recognition_latency.evaluate(data), "SC-206") == (
        "INFO",
        "non-gating (would be PASS)",
    )
    slow = {"runs": 100, "summary": {"latency_ms_p50": 2500.0, "latency_ms_p95": 3100.0}}
    assert "would be FAIL" in (status(recognition_latency.evaluate(slow), "SC-206")[1] or "")
    st, reason = status(recognition_latency.evaluate(None), "SC-206")
    assert st == "INFO" and "would be BLOCKED" in (reason or "")


# --- missing or mismatching corpus --------------------------------------------------------------


def _pin(**kw: Any) -> CorpusPin:
    base = {
        "label": "t",
        "split_id": "phase2-v1",
        "split_frozen_sha256": "sha256:x",
        "vocabulary": "phase2-v1",
        "dictionary_id": "d",
        "matcher": "pare-dtw-slope2-v1",
        "fitted_at": "2026-12-06",
    }
    return CorpusPin(**{**base, **kw})  # type: ignore[arg-type]


def test_missing_bundle_blocks(tmp_path: Path) -> None:
    from pare.config.loader import config_from_dict

    res = prepare(_pin(bundle=tmp_path / "nope"), tmp_path / "w", config_from_dict({}, ROOT))
    assert res.status == "blocked" and "bundle missing" in (res.reason or "")
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "bundle.json").write_text("{}", encoding="utf-8")
    res = prepare(
        _pin(bundle=tmp_path / "b", bundle_sha256="sha256:0"),
        tmp_path / "w",
        config_from_dict({}, ROOT),
    )
    assert res.status == "blocked" and "digest mismatch" in (res.reason or "")


@pytest.mark.parametrize(
    "module",
    [
        recognition_accuracy,
        rejection,
        robustness,
        representation_comparison,
        dictionary_reproducibility,
        recognition_trace,
        recognition_latency,
    ],
)
def test_every_collector_blocks_without_pin(module: Any, tmp_path: Path) -> None:
    from pare.config.loader import config_from_dict
    from pare.evaluation.collectors.base import CollectContext

    ctx = CollectContext(ROOT, tmp_path / "work", config_from_dict({}, ROOT), {})
    ev = module.collect(ctx)
    assert ev.status == "blocked" and "corpus_pin" in (ev.reason or "")
