"""T044 - the human cohort record script (R2-004) and cohort import layout validation."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import numpy as np

from pare.audio.encode import pcm16_wav_bytes
from pare.corpus.record_script import (
    TAKE_ROLES,
    load_plan,
    make_plan,
    validate_layout,
    write_skeleton,
)

WORDS = ["yes", "no", "house"]
OOV = ["table", "paper"]


def test_seven_takes_per_word_plus_oov_and_silence() -> None:
    plan = make_plan(["spk01", "spk02"], WORDS, OOV, seed=3)
    prompts = plan.prompts["spk01"]
    kinds = Counter(p.kind for p in prompts)
    assert kinds == {"word": 21, "oov": 4, "silence": 1}
    assert Counter(p.word for p in prompts if p.kind == "word") == dict.fromkeys(WORDS, 7)
    assert [TAKE_ROLES[t] for t in range(1, 8)] == [
        "reference",
        "reference",
        "validation",
        "test",
        "test",
        "test",
        "spare",
    ]
    assert {p.role for p in prompts if p.kind != "word"} == {"test"}


def test_order_is_seeded_and_differs_per_speaker() -> None:
    a = make_plan(["spk01", "spk02"], WORDS, OOV, seed=3)
    b = make_plan(["spk01", "spk02"], WORDS, OOV, seed=3)
    c = make_plan(["spk01", "spk02"], WORDS, OOV, seed=4)
    assert a.prompts == b.prompts
    assert a.prompts["spk01"] != c.prompts["spk01"]
    assert a.prompts["spk01"] != a.prompts["spk02"]
    natural = sorted(a.prompts["spk01"], key=lambda p: (p.kind, p.word, p.take))
    assert a.prompts["spk01"] != natural


def test_skeleton_and_plan_round_trip(tmp_path: Path) -> None:
    plan = make_plan(["spk01"], WORDS, OOV, seed=1)
    write_skeleton(plan, tmp_path)
    assert (tmp_path / "spk01" / "yes").is_dir() and (tmp_path / "spk01" / "_silence").is_dir()
    assert "spk01/yes/" in (tmp_path / "spk01" / "prompts.txt").read_text(encoding="utf-8")
    assert load_plan(tmp_path).prompts == plan.prompts


def test_layout_validation_reports_missing_and_extra(tmp_path: Path) -> None:
    plan = make_plan(["spk01"], WORDS, OOV, seed=1)
    write_skeleton(plan, tmp_path)
    wav = pcm16_wav_bytes(0.1 * np.sin(np.arange(8000) / 5), 16000)
    for p in plan.all_prompts():
        if p.path != "spk01/yes/7.wav":
            (tmp_path / p.path).write_bytes(wav)
    (tmp_path / "spk01" / "yes" / "8.wav").write_bytes(wav)
    report = validate_layout(tmp_path, plan)
    assert report == {"missing": ["spk01/yes/7.wav"], "extra": ["spk01/yes/8.wav"]}


def test_cohort_import_assigns_roles_from_takes(tmp_path: Path) -> None:
    from pare.corpus.importer import import_samples
    from pare.corpus.registry import CorpusStore
    from pare.corpus.rights import RightsRecord

    plan = make_plan(["spk01"], ["yes"], ["table"], seed=1)
    write_skeleton(plan, tmp_path / "cohort")
    for k, p in enumerate(plan.all_prompts()):
        (tmp_path / "cohort" / p.path).write_bytes(
            pcm16_wav_bytes(0.2 * np.sin(np.arange(9000) / (4 + k)), 16000)
        )
    rights = RightsRecord(
        rights_id="consent_spk01",
        kind="consent",
        licence_id="consent",
        attribution="spk01",
        source_url="local",
        consent_scope="research",
        rights_status="approved",
    )
    store = CorpusStore(tmp_path / "data")
    report = import_samples(tmp_path / "cohort", rights, store, kind="human")
    assert report.imported == 10 and not report.refused
    by_take = {(s.normalized_text, s.synthesis_settings["take"]): s for s in store.samples()}
    assert by_take[("yes", 1)].synthesis_settings["grid_role"] == "reference"
    assert by_take[("yes", 3)].synthesis_settings["grid_role"] == "validation"
    assert by_take[("yes", 7)].synthesis_settings["grid_role"] == "spare"
    assert by_take[("table", 1)].synthesis_settings["grid_role"] == "test"
    silence = next(s for s in store.samples() if s.target_kind == "non_speech")
    assert silence.synthesis_settings["trial_source"] == "human_cohort"
    assert all(s.synthesis_settings["trial_source"] == "human_cohort" for s in store.samples())
    assert {s.identity_group for s in store.samples()} == {"cohort-spk01"}


def test_cli_record_script(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    import json

    from pare.cli.main import main

    code = main(
        [
            "--json",
            "corpus",
            "record-script",
            "--speakers",
            "spk01,spk02",
            "--oov",
            "10",
            "--out",
            str(tmp_path / "cohort"),
        ]
    )
    doc = json.loads(capsys.readouterr().out)
    assert code == 0 and doc["prompts_each"] == 50 * 7 + 10 * 2 + 1
    assert (tmp_path / "cohort" / "record-plan.json").is_file()
