"""``pare vocab show|validate`` (contracts 002 cli.md §1; quickstart scenario 2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pare.cli.main import main

ROOT = Path(__file__).resolve().parents[2]
PHASE2 = ROOT / "src" / "pare" / "vocabulary" / "data" / "phase2-v1.toml"


def _json(capsys: pytest.CaptureFixture[str], argv: list[str]) -> tuple[int, dict[str, object]]:
    code = main(["--json", *argv])
    return code, json.loads(capsys.readouterr().out)


def test_show_phase2_vocabulary(capsys: pytest.CaptureFixture[str]) -> None:
    code, doc = _json(capsys, ["vocab", "show", "phase2-v1"])
    assert code == 0
    vocab = doc["vocabulary"]
    assert isinstance(vocab, dict)
    words = vocab["words"]
    assert isinstance(words, list) and len(words) == 50
    covered = [w for w in words if w["human_sources"]]
    assert len(covered) == 35
    assert {s for w in covered for s in w["human_sources"]} == {"rights_speech_commands_v002"}
    house = next(w for w in words if w["word_id"] == "house")
    assert house["pronunciations"] and "mouse" in house["confusable_with"]
    assert vocab["content_sha256"].startswith("sha256:")
    assert len(vocab["oov_words"]) == 40


def test_show_defaults_to_the_configured_vocabulary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = tmp_path / "pare.toml"
    cfg.write_text('[recognition]\nvocabulary = "phase2-v1"\n', encoding="utf-8")
    code, doc = _json(capsys, ["--config", str(cfg), "vocab", "show"])
    assert code == 0
    vocab = doc["vocabulary"]
    assert isinstance(vocab, dict) and vocab["vocabulary_id"] == "phase2-v1"


def test_show_human_output_lists_coverage(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["vocab", "show", "phase2-v1"]) == 0
    out = capsys.readouterr().out
    assert "phase2-v1" in out and "50 words" in out
    assert "35 with licensed human recordings" in out
    assert "house" in out


def test_validate_accepts_phase2(capsys: pytest.CaptureFixture[str]) -> None:
    code, doc = _json(capsys, ["vocab", "validate", str(PHASE2)])
    assert code == 0 and doc["valid"] is True and doc["words"] == 50


def test_validate_refuses_a_homophone(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Quickstart scenario 2: adding "for" next to "four" (both F AO R) is refused."""
    lexicon = (PHASE2.parent / "lexicon-phase2.toml").read_text(encoding="utf-8")
    (tmp_path / "lexicon.toml").write_text(
        lexicon.replace('four = ["F AO1 R"]', 'four = ["F AO1 R"]\nfor = ["F AO1 R"]'),
        encoding="utf-8",
    )
    text = PHASE2.read_text(encoding="utf-8")
    text = text.replace("word_count = 50", "word_count = 51")
    text = text.replace('lexicon = "lexicon-phase2"', 'lexicon = "lexicon.toml"')
    copy = tmp_path / "homophone.toml"
    copy.write_text(text + '\n[[words]]\nword_id = "for"\n', encoding="utf-8")
    code, doc = _json(capsys, ["vocab", "validate", str(copy)])
    assert code == 2
    refusal = doc["refusal"]
    assert isinstance(refusal, dict) and refusal["code"] == "E-VOCAB-HOMOPHONE"


def test_validate_missing_file_is_an_argument_error(capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = _json(capsys, ["vocab", "validate", "no-such-vocabulary.toml"])
    assert code == 4
