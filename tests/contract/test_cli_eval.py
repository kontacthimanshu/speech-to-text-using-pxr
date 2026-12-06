"""T065 - CLI contract for ``eval run`` / ``eval compare`` and ``reject fit --representation``."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pare.cli.main import main

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("cli-eval")
    shutil.copytree(FIXTURES, root / "data")
    (root / "pare.toml").write_text(
        '[paths]\ndata_root = "data"\n[recognition]\nvocabulary = "data/vocabulary.toml"\n',
        encoding="utf-8",
    )
    cfg = ["--config", str(root / "pare.toml")]
    dict_args = ["dict", "build", "--split", "fixture-v1", "--id", "fx", "--out", str(root / "d")]
    assert main([*cfg, *dict_args, "--vocabulary", str(root / "data" / "vocabulary.toml")]) == 0
    return root


def _cfg(project: Path) -> list[str]:
    return ["--config", str(project / "pare.toml")]


def _json(capsys: pytest.CaptureFixture[str], argv: list[str]) -> tuple[int, dict]:  # type: ignore[type-arg]
    code = main(argv)
    return code, json.loads(capsys.readouterr().out)


@pytest.fixture(scope="module")
def runs(project: Path) -> dict[str, Path]:
    out: dict[str, Path] = {}
    dictionary = str(project / "d" / "fx.pxrdict")
    for rep in ("primary:pxr", "baseline:float-logmel"):
        rule = project / "rules" / f"{rep.replace(':', '-')}.json"
        assert (
            main(
                [
                    *_cfg(project),
                    "--json",
                    "reject",
                    "fit",
                    "--split",
                    "fixture-v1",
                    "--dict",
                    dictionary,
                    "--representation",
                    rep,
                    "--out",
                    str(rule),
                ]
            )
            == 0
        )
        assert (
            main(
                [
                    *_cfg(project),
                    "--json",
                    "eval",
                    "run",
                    "--split",
                    "fixture-v1",
                    "--dict",
                    dictionary,
                    "--rule",
                    str(rule),
                    "--representation",
                    rep,
                    "--out-dir",
                    str(project / "eval"),
                ]
            )
            == 0
        )
        out[rep] = rule
    return out


def test_eval_run_json(
    project: Path, runs: dict[str, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    rule = runs["primary:pxr"]
    code, doc = _json(
        capsys,
        [
            *_cfg(project),
            "--json",
            "eval",
            "run",
            "--split",
            "fixture-v1",
            "--dict",
            str(project / "d" / "fx.pxrdict"),
            "--rule",
            str(rule),
            "--out-dir",
            str(project / "eval"),
        ],
    )
    assert code == 0 and doc["status"] == "ok"
    assert doc["run"]["representation"] == "primary:pxr" and doc["run"]["role"] == "test"
    assert doc["run"]["rule_state"] == "frozen"
    assert json.loads(rule.read_text(encoding="utf-8"))["state"] == "frozen"
    assert (Path(doc["directory"]) / "metrics.json").is_file()


def test_eval_compare_side_by_side(
    project: Path, runs: dict[str, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    dirs = sorted((project / "eval").iterdir())
    assert len(dirs) == 2
    capsys.readouterr()
    code, doc = _json(capsys, [*_cfg(project), "--json", "eval", "compare", *map(str, dirs)])
    assert code == 0
    assert sorted(doc["representations"]) == ["baseline:float-logmel", "primary:pxr"]
    row = next(r for r in doc["rows"] if r["metric"] == "top1" and r["source"] == "synthetic")
    assert len(row["values"]) == 2 and row["difference_from_first"][0] == 0.0
    code = main([*_cfg(project), "eval", "compare", *map(str, dirs)])
    out = capsys.readouterr().out
    assert code == 0 and "top1" in out and "baseline:float-logmel" in out


def test_compare_refuses_different_trial_sets(
    project: Path, runs: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        main(
            [
                *_cfg(project),
                "--json",
                "eval",
                "run",
                "--split",
                "fixture-v1",
                "--dict",
                str(project / "d" / "fx.pxrdict"),
                "--role",
                "validation",
                "--out-dir",
                str(tmp_path),
            ]
        )
        == 0
    )
    validation_run = next(tmp_path.iterdir())
    test_run = sorted((project / "eval").iterdir())[0]
    capsys.readouterr()
    code, doc = _json(
        capsys, [*_cfg(project), "--json", "eval", "compare", str(test_run), str(validation_run)]
    )
    assert code == 2 and doc["refusal"]["code"] == "E-EVAL-INCOMPARABLE"


def test_rule_of_another_representation_is_refused(
    project: Path, runs: dict[str, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    code, doc = _json(
        capsys,
        [
            *_cfg(project),
            "--json",
            "eval",
            "run",
            "--split",
            "fixture-v1",
            "--dict",
            str(project / "d" / "fx.pxrdict"),
            "--rule",
            str(runs["baseline:float-logmel"]),
            "--representation",
            "primary:pxr",
            "--out-dir",
            str(tmp_path),
        ],
    )
    assert code == 2 and doc["refusal"]["code"] == "E-REJECT-MISMATCH"


def test_reject_fit_records_the_representation(runs: dict[str, Path]) -> None:
    doc = json.loads(runs["baseline:float-logmel"].read_text(encoding="utf-8"))
    assert doc["representation"] == "baseline:float-logmel"
    assert (
        runs["baseline:float-logmel"]
        .with_name(runs["baseline:float-logmel"].stem + ".tradeoff.csv")
        .is_file()
    )
