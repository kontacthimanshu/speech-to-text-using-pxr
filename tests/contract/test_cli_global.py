"""T015 - global CLI contract (contracts/cli.md §1, §3)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from pare.cli.main import ExitCode, main

CLI_CONTRACT = (
    Path(__file__).resolve().parents[2]
    / "specs"
    / "001-pare-acoustic-recognition"
    / "contracts"
    / "cli.md"
)


def _contract_verbs() -> set[str]:
    text = CLI_CONTRACT.read_text(encoding="utf-8")
    section = text.split("## 2. Verbs", 1)[1].split("## 3.", 1)[0]
    return {m.group(1) for m in re.finditer(r"^### `pare ([a-z-]+)", section, re.MULTILINE)}


def test_help_lists_every_contract_verb(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--help"]) == 0
    out = capsys.readouterr().out
    verbs = _contract_verbs()
    assert verbs >= {"audio", "convert", "convert-batch", "pxr", "viz", "corpus", "env", "gate"}
    for verb in verbs:
        assert re.search(rf"\b{re.escape(verb)}\b", out), f"verb {verb!r} missing from --help"


def test_unknown_verb_exits_4(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["no-such-verb"]) == 4
    assert main(["env", "fingerprint", "--no-such-option"]) == 4
    capsys.readouterr()


def test_json_mode_emits_exactly_one_object(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_file = tmp_path / "f.json"
    code = main(["--json", "env", "fingerprint", "--out", str(out_file)])
    assert code == 0
    stdout = capsys.readouterr().out
    payload = json.loads(stdout)
    assert isinstance(payload, dict)
    assert payload["status"] == "ok"
    assert json.loads(out_file.read_text(encoding="utf-8"))["env_id"].startswith("sha256:")


def test_console_entry_point_runs() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "pare.cli.main", "--json", "env", "fingerprint"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["fingerprint"]["threads_used"] == 1


def test_exit_code_values_match_contract() -> None:
    assert {e.value for e in ExitCode} == {0, 1, 2, 4, 5, 6, 7, 10, 11}
    assert ExitCode.GATE_FAIL == 10
    assert ExitCode.GATE_BLOCKED == 11


@pytest.mark.parametrize(
    "argv",
    [
        ["pxr", "decode", "no-such-file.pxr"],
        ["convert", "no-such-file.wav", "--out-dir", "out"],
    ],
)
def test_missing_input_is_an_argument_error(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    argv: list[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    code = main(["--json", *argv])
    payload = json.loads(capsys.readouterr().out)
    assert code == 4
    assert payload["refusal"]["code"] == "E-ARGS"
    assert payload["refusal"]["found"] == next(a for a in argv if a.startswith("no-such"))
    assert str(tmp_path) not in json.dumps(payload)  # no absolute paths in the refusal


def test_module_entry_point_runs() -> None:
    done = subprocess.run(
        [sys.executable, "-m", "pare", "--help"], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0 and "usage: pare" in done.stdout


PHASE2_VERBS = ("vocab", "dict", "recognise", "recognise-batch", "reject", "eval")


def test_help_lists_every_increment_002_verb(capsys: pytest.CaptureFixture[str]) -> None:
    """T004 - the Phase 2 verbs are registered (contracts 002 cli.md)."""
    assert main(["--help"]) == 0
    out = capsys.readouterr().out
    for verb in PHASE2_VERBS:
        assert re.search(rf"(?m)^\s+{re.escape(verb)}\s", out), f"verb {verb!r} missing"
