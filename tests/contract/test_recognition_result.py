"""T022 - the recognition result contract (contracts/recognition-result.md rules 1-7)."""

from __future__ import annotations

import json
import shutil
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from pare.recognition import recognise
from pare.recognition.result import SCORE_SEMANTICS, RecognitionResult

BANNED = ("probab", "likelihood", "confidence", "%")


def _strings(node: Any, trail: str = "") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(node, dict):
        for key, value in node.items():
            found.append((f"{trail}.{key}", str(key)))
            found += _strings(value, f"{trail}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found += _strings(value, f"{trail}[{i}]")
    elif isinstance(node, str):
        found.append((trail, node))
    return found


@pytest.fixture(scope="module")
def results(
    recognition_fixture_dictionary: Any,
    recognition_fixture_samples: Any,
    tmp_path_factory: pytest.TempPathFactory,
) -> list[RecognitionResult]:
    tests = recognition_fixture_samples["test"]
    chosen = [t for t in tests if t[0].target_kind == "word"][:6]
    chosen += [t for t in tests if t[0].target_kind == "non_speech"]
    out = [recognise(pxr, recognition_fixture_dictionary) for _, pxr, _ in chosen]
    bare = tmp_path_factory.mktemp("bare") / "no-sidecar.pxr"
    shutil.copyfile(chosen[0][1], bare)
    out.append(recognise(bare, recognition_fixture_dictionary))
    return out


def test_schema_and_semantics(results: list[RecognitionResult]) -> None:
    for r in results:
        doc = r.model_dump(mode="json")
        assert doc["schema"] == "pare-recognition-result/1"
        assert (
            doc["score_semantics"]
            == SCORE_SEMANTICS
            == "distance: lower is closer; not a probability"
        )
        assert set(doc) == {
            "schema",
            "input",
            "outcome",
            "word",
            "reason",
            "margin",
            "candidates",
            "alignment",
            "versions",
            "quality_flags",
            "score_semantics",
        }
        assert set(doc["versions"]) == {
            "pare",
            "dictionary_id",
            "dictionary_format_version",
            "dictionary_sha256",
            "matcher_id",
            "frontend_id",
            "rejection_rule_id",
            "feature_config_id",
        }


def test_rule_1_word_iff_recognised(results: list[RecognitionResult]) -> None:
    for r in results:
        assert (r.word is not None) == (r.outcome == "recognised")
        if r.word is not None:
            assert r.word == r.candidates[0].word


def test_rule_2_reason_iff_not_recognised(results: list[RecognitionResult]) -> None:
    for r in results:
        if r.outcome == "recognised":
            assert r.reason is None
        elif r.reason is None:
            assert r.outcome == "uncertain" and "no_rejection_rule" in r.quality_flags


def test_rule_3_candidates_sorted_ranked_and_sized(results: list[RecognitionResult]) -> None:
    for r in results:
        cands = r.candidates
        assert [c.rank for c in cands] == list(range(1, len(cands) + 1))
        assert cands == sorted(cands, key=lambda c: (c.distance_norm, c.word))
        if r.reason in ("no_speech", "duration_out_of_range"):
            assert cands == []
        else:
            assert 1 <= len(cands) <= 3


def test_rule_3_word_inputs_get_three_candidates(results: list[RecognitionResult]) -> None:
    assert all(len(r.candidates) == 3 for r in results[:6])


def test_rule_4_no_probability_language(results: list[RecognitionResult]) -> None:
    for r in results:
        for where, text in _strings(r.model_dump(mode="json")):
            if where == ".score_semantics":
                continue
            assert not any(b in text.lower() for b in BANNED), (where, text)


def test_rule_5_alignment_path_shape(results: list[RecognitionResult]) -> None:
    for r in results:
        if r.alignment is None:
            continue
        pairs = r.alignment.pairs
        qs, ts = r.alignment.query_frames, r.alignment.template_frames
        assert pairs[0] == (0, 0)
        assert pairs[-1] == (qs[1] - qs[0] - 1, ts[1] - ts[0] - 1)
        for (i0, j0), (i1, j1) in pairwise(pairs):
            assert (i1 - i0, j1 - j0) in {(1, 1), (0, 1), (1, 0)}


def test_rule_6_seconds_null_without_sidecar(results: list[RecognitionResult]) -> None:
    bare = results[-1]
    assert "timing_unknown" in bare.quality_flags
    assert bare.input.sidecar is False
    assert bare.alignment is not None and bare.alignment.seconds is None
    timed = results[0]
    assert timed.alignment is not None and timed.alignment.seconds is not None
    assert len(timed.alignment.seconds) == len(timed.alignment.pairs)


def test_rule_7_repeat_is_byte_identical(
    recognition_fixture_dictionary: Any, recognition_fixture_samples: Any
) -> None:
    _, pxr, _ = recognition_fixture_samples["test"][0]
    a = recognise(pxr, recognition_fixture_dictionary).to_json()
    b = recognise(Path(pxr), recognition_fixture_dictionary).to_json()
    assert a == b
    doc = json.loads(a)
    assert (
        a
        == (
            json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        ).encode()
    )
