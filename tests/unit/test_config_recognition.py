"""T003 - the ``[recognition]`` configuration section (increment 002, FR-216)."""

from __future__ import annotations

from pathlib import Path

import pytest

from pare.config.loader import load_config
from pare.errors import ConfigError

REPO = Path(__file__).resolve().parents[2]


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "pare.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_defaults_when_section_absent(tmp_path: Path) -> None:
    rec = load_config(_write(tmp_path, "")).recognition
    assert rec.vocabulary == "phase2-v1"
    assert rec.matcher == "pare-dtw-slope2-v1"
    assert rec.dictionary is None
    assert rec.rejection_rule is None
    assert rec.limits.max_templates == 20000
    assert rec.limits.max_dict_bytes == 536870912
    assert rec.limits.max_input_s == 10.0
    assert rec.limits.max_dtw_cells == 1500000000


def test_repository_config_declares_the_section() -> None:
    rec = load_config(REPO / "pare.toml").recognition
    assert rec.vocabulary == "phase2-v1"
    assert rec.matcher == "pare-dtw-slope2-v1"
    assert rec.limits.max_templates == 20000


def test_paths_resolve_against_config_dir(tmp_path: Path) -> None:
    text = '[recognition]\ndictionary = "dicts/a.pxrdict"\nrejection_rule = "rules/r.json"\n'
    rec = load_config(_write(tmp_path, text)).recognition
    assert rec.dictionary == tmp_path / "dicts" / "a.pxrdict"
    assert rec.rejection_rule == tmp_path / "rules" / "r.json"


def test_absolute_dictionary_path_refused(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        load_config(_write(tmp_path, '[recognition]\ndictionary = "C:/x/a.pxrdict"\n'))


@pytest.mark.parametrize(
    "line",
    [
        "unknown = 1",
        "[recognition.limits]\nmax_templates = 0",
        "[recognition.limits]\nmax_input_s = -1.0",
    ],
)
def test_invalid_values_refused(tmp_path: Path, line: str) -> None:
    with pytest.raises(ConfigError):
        load_config(_write(tmp_path, f"[recognition]\n{line}\n"))


def test_vocabulary_toml_path_is_relative_to_the_config(tmp_path: Path) -> None:
    from pare.config.loader import config_from_dict

    cfg = config_from_dict({"recognition": {"vocabulary": "v/x.toml"}}, tmp_path)
    assert Path(cfg.recognition.vocabulary) == (tmp_path / "v" / "x.toml").resolve()
    assert (
        config_from_dict(
            {"recognition": {"vocabulary": "phase2-v1"}}, tmp_path
        ).recognition.vocabulary
        == "phase2-v1"
    )
