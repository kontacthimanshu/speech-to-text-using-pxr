"""T064 - evaluation runs on the fixture split, and hand-checked metric arithmetic."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

import pytest

from pare.config.loader import config_from_dict
from pare.corpus.registry import CorpusStore
from pare.errors import CorpusRefused
from pare.evaluation.recognition_eval import (
    compute_metrics,
    confusion_rows,
    group_metrics,
    per_speaker_rows,
    run_evaluation,
)
from pare.evaluation.scoring import TrialOutcome
from pare.evaluation.trials import Trial, build_trials
from pare.evaluation.uncertainty import cluster_bootstrap, wilson
from pare.matching import get_matcher
from pare.recognition.fitting import fit_on_split
from pare.recognition.rejection import freeze_rule, save_rule
from pare.tools.recognition_fixtures import FIXTURE_SPLIT
from pare.vocabulary import load_vocabulary

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


@pytest.fixture(scope="module")
def run(recognition_fixture_dictionary: Any, tmp_path_factory: pytest.TempPathFactory) -> Any:
    store = CorpusStore(FIXTURES)
    vocab = load_vocabulary(FIXTURES / "vocabulary.toml")
    cfg = config_from_dict({}, Path.cwd())
    matcher = get_matcher("pare-dtw-slope2-v1")
    rule, _ = fit_on_split(
        FIXTURE_SPLIT,
        store,
        vocab,
        recognition_fixture_dictionary,
        matcher=matcher,
        cfg=cfg,
        fitted_at="2026-12-06",
    )
    out = tmp_path_factory.mktemp("eval")
    rule = freeze_rule(save_rule(rule, out / "rule.json"))
    result = run_evaluation(
        FIXTURE_SPLIT,
        store,
        vocab,
        recognition_fixture_dictionary,
        matcher=matcher,
        cfg=cfg,
        rule=rule,
        out_dir=out,
        conditions=("clean", "white10db"),
        env_id="sha256:test",
    )
    return result, rule, store, vocab


def test_trials_come_from_build_trials(run: Any) -> None:
    result, _, store, vocab = run
    trials = build_trials(FIXTURE_SPLIT, "test", store, vocab)
    clean = [o.trial for o in result.outcomes if o.condition == "clean"]
    assert clean == trials
    assert result.run["n_trials"] == len(trials)
    assert len(result.outcomes) == 2 * len(trials)


def test_files_and_latency(run: Any) -> None:
    result, rule, _, _ = run
    names = {p.name for p in result.directory.iterdir()}
    assert names == {
        "run.json",
        "metrics.json",
        "trials.jsonl",
        "confusion.csv",
        "per_speaker.csv",
        "tradeoff.csv",
    }
    doc = json.loads((result.directory / "run.json").read_text(encoding="utf-8"))
    assert doc["rule_sha256"] == rule.content_sha256 and doc["representation"] == "primary:pxr"
    rows = [json.loads(x) for x in (result.directory / "trials.jsonl").read_text().splitlines()]
    assert all(r["latency_ms"] > 0 for r in rows)
    assert {r["condition"] for r in rows} == {"clean", "white10db"}


def test_operating_point_and_source_groups(run: Any) -> None:
    result, rule, _, _ = run
    point = result.metrics["operating_point"]
    assert point["tau_distance"] == rule.tau_distance
    assert point["unknown_rejection"]["denominator"] > 0
    groups = result.metrics["by_condition"]["clean"]
    assert "synthetic" in groups
    for src, group in groups.items():
        assert group["n_trials"] > 0, src


def test_same_inputs_same_run_id(
    run: Any, recognition_fixture_dictionary: Any, tmp_path: Path
) -> None:
    result, rule, store, vocab = run
    again = run_evaluation(
        FIXTURE_SPLIT,
        store,
        vocab,
        recognition_fixture_dictionary,
        matcher=get_matcher("pare-dtw-slope2-v1"),
        cfg=config_from_dict({}, Path.cwd()),
        rule=rule,
        out_dir=tmp_path,
        conditions=("clean", "white10db"),
        env_id="sha256:test",
    )
    assert again.run_id == result.run_id
    assert again.metrics == result.metrics


def test_bg10db_without_real_noise_is_refused(
    run: Any, recognition_fixture_dictionary: Any, tmp_path: Path
) -> None:
    _, rule, store, vocab = run
    if any(s.synthesis_settings.get("trial_source") == "real_noise" for s in store.samples()):
        pytest.skip("fixture has real noise")
    with pytest.raises(CorpusRefused):
        run_evaluation(
            FIXTURE_SPLIT,
            store,
            vocab,
            recognition_fixture_dictionary,
            matcher=get_matcher("pare-dtw-slope2-v1"),
            cfg=config_from_dict({}, Path.cwd()),
            rule=rule,
            out_dir=tmp_path,
            conditions=("bg10db",),
            env_id="sha256:test",
        )


# --- hand-checked arithmetic on 10 synthetic outcomes ---------------------------------------------


def _o(
    truth: str,
    spk: str,
    ranked: list[str],
    outcome: str,
    source: str = "synthetic",
    cond: str = "clean",
) -> TrialOutcome:
    category = (
        "invocab" if not truth.startswith("__") else ("oov" if truth == "__oov__" else "nonspeech")
    )
    trial = Trial(
        sample_id=f"s{truth}{spk}{len(ranked)}{outcome}",
        truth=truth,
        category=category,
        source=source,
        speaker=spk,
        role="test",
    )  # type: ignore[arg-type]
    cands = tuple((w, float(i + 1), "t") for i, w in enumerate(ranked))
    return TrialOutcome(trial, cond, "ok", outcome, None, cands, 1.0, 1.0)


TEN = [
    _o("yes", "a", ["yes", "no", "bed"], "recognised"),  # top1, rec+correct
    _o("yes", "a", ["no", "yes", "bed"], "recognised"),  # top3 only, wrong recognised
    _o("no", "a", ["no", "yes", "bed"], "uncertain"),  # top1, false rejection
    _o("no", "b", ["bed", "bad", "no"], "rejected"),  # top3, false rejection
    _o("bed", "b", ["bad", "yes", "no"], "recognised"),  # miss
    _o("bed", "b", ["bed", "bad", "no"], "recognised"),  # top1, rec+correct
    _o("__oov__", "a", ["yes", "no", "bed"], "rejected"),  # unknown rejected
    _o("__oov__", "b", ["no", "yes", "bed"], "recognised"),  # unknown accepted
    _o("__nonspeech__", "a", ["bed", "no", "yes"], "rejected"),
    _o("__nonspeech__", "b", ["yes", "no", "bed"], "uncertain"),
]


def test_metrics_by_hand() -> None:
    m = group_metrics(TEN)["metrics"]
    assert (m["top1"]["numerator"], m["top1"]["denominator"]) == (3, 6)
    assert (m["top3"]["numerator"], m["top3"]["denominator"]) == (5, 6)
    assert m["invocab_false_rejection"]["numerator"] == 2
    assert m["recognised_and_correct"]["numerator"] == 2
    assert (m["unknown_rejection"]["numerator"], m["unknown_rejection"]["denominator"]) == (3, 4)
    assert m["top1"]["value"] == 0.5


def test_confusion_and_per_speaker() -> None:
    rows = confusion_rows(TEN)
    header, body = rows[0], {r[0]: r[1:] for r in rows[1:]}
    assert header[-1] == "__not_recognised__"
    col = {name: i for i, name in enumerate(header[1:])}
    assert body["yes"][col["yes"]] == "1" and body["yes"][col["no"]] == "1"
    assert body["no"][col["__not_recognised__"]] == "2"
    assert body["__oov__"][col["no"]] == "1"
    assert sum(int(v) for r in rows[1:] for v in r[1:]) == 10
    speakers = {(r[1], r[2]): r for r in per_speaker_rows(TEN)[1:]}
    a = speakers[("synthetic", "a")]
    assert a[3] == "3" and a[4] == f"{2 / 3:.6f}" and a[7] == "2" and a[8] == "1.000000"


def test_groups_never_pool_sources_or_conditions() -> None:
    mixed = [
        *TEN,
        _o("yes", "c", ["yes"], "recognised", source="synthetic_unseen"),
        _o("yes", "a", ["no"], "recognised", cond="white10db"),
    ]
    by = compute_metrics(mixed, None)["by_condition"]
    assert by["clean"]["synthetic"]["n_trials"] == 10
    assert by["clean"]["synthetic_unseen"]["n_trials"] == 1
    assert by["white10db"]["synthetic"]["metrics"]["top1"]["value"] == 0.0


def test_wilson_formula() -> None:
    lo, hi = wilson(3, 6)
    z = 1.959963984540054
    p, n = 0.5, 6
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    assert lo == pytest.approx(centre - half, abs=1e-6)
    assert hi == pytest.approx(centre + half, abs=1e-6)
    assert wilson(0, 10)[0] == 0.0 and wilson(10, 10)[1] == 1.0


def test_cluster_bootstrap_is_deterministic() -> None:
    clusters = [(9, 10), (7, 10), (10, 10), (4, 10)]
    a = cluster_bootstrap(clusters, seed=0)
    assert a == cluster_bootstrap(clusters, seed=0)
    assert a is not None and a[0] < 0.75 < a[1]
    assert cluster_bootstrap([(3, 5)]) is None


def test_per_speaker_csv_parses(run: Any) -> None:
    result, _, _, _ = run
    with (result.directory / "per_speaker.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert rows and {"condition", "source", "speaker"} <= set(rows[0])
