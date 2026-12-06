"""T036 - CLI contract for ``reject fit`` and ``reject show``."""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import pytest

from pare.cli.main import main

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("reject")
    shutil.copytree(FIXTURES, root / "data")
    (root / "pare.toml").write_text(
        '[paths]\ndata_root = "data"\n\n[recognition]\nvocabulary = "data/vocabulary.toml"\n',
        encoding="utf-8",
    )
    code = main(
        [
            "--config",
            str(root / "pare.toml"),
            "dict",
            "build",
            "--split",
            "fixture-v1",
            "--id",
            "fx",
            "--out",
            str(root / "dicts"),
        ]
    )
    assert code == 0
    return root


def _run(capsys: pytest.CaptureFixture[str], project: Path, *argv: str) -> tuple[int, str]:
    code = main(["--config", str(project / "pare.toml"), *argv])
    return code, capsys.readouterr().out


@pytest.fixture(scope="module")
def rule_path(project: Path) -> Path:
    out = project / "rules" / "fx.json"
    code = main(
        [
            "--config",
            str(project / "pare.toml"),
            "reject",
            "fit",
            "--split",
            "fixture-v1",
            "--dict",
            str(project / "dicts" / "fx.pxrdict"),
            "--out",
            str(out),
        ]
    )
    assert code == 0
    return out


def test_fit_writes_rule_and_tradeoff(rule_path: Path) -> None:
    rule = json.loads(rule_path.read_text(encoding="utf-8"))
    assert rule["rule_id"] == "pare-reject-v1" and rule["state"] == "fitted"
    assert rule["representation"] == "primary:pxr"
    assert rule["matcher_id"] == "pare-dtw-slope2-v1"
    assert rule["fit_target"] == {"distance_quantile": 0.97, "max_invocab_nonrecognised": 0.03}
    curve = rule_path.with_name("fx.tradeoff.csv")
    with curve.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert list(rows[0]) == ["threshold", "unknown_rejection", "invocab_false_rejection"]
    assert len(rows) >= 10


def test_fit_json_summary(
    project: Path, rule_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out = _run(
        capsys,
        project,
        "--json",
        "reject",
        "fit",
        "--split",
        "fixture-v1",
        "--dict",
        str(project / "dicts" / "fx.pxrdict"),
        "--out",
        str(tmp_path / "r.json"),
    )
    assert code == 0
    doc = json.loads(out)
    assert doc["status"] == "ok"
    assert doc["tau_distance"] > 0 and doc["tau_margin"] >= 0
    assert doc["fit_report"]["n_invocab"] == 18
    assert doc["tradeoff"].endswith("r.tradeoff.csv")


def test_fit_in_parallel_gives_the_same_rule(
    project: Path, rule_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--jobs`` only spreads the scoring over worker processes; the rule is identical."""
    code, out = _run(
        capsys,
        project,
        "--json",
        "reject",
        "fit",
        "--split",
        "fixture-v1",
        "--dict",
        str(project / "dicts" / "fx.pxrdict"),
        "--jobs",
        "2",
        "--out",
        str(tmp_path / "par.json"),
    )
    assert code == 0
    serial = json.loads(rule_path.read_text(encoding="utf-8"))
    assert json.loads(out)["content_sha256"] == serial["content_sha256"]


def test_show_human_and_json(
    project: Path, rule_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out = _run(capsys, project, "reject", "show", str(rule_path))
    assert code == 0
    assert "tau_distance" in out and "state: fitted" in out and "fit_trials_sha256" in out
    code, out = _run(capsys, project, "--json", "reject", "show", str(rule_path))
    doc = json.loads(out)
    assert doc["rule"]["state"] == "fitted"


def test_recognise_with_the_rule_can_recognise(
    project: Path, rule_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pxr_dir = project / "data" / "corpus" / "pxr"
    samples = sorted((project / "data" / "corpus" / "samples").glob("*.json"))
    outcomes = []
    for path in samples:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc["split"] == "test" and doc["intended_text"] in ("no", "yes"):
            pxr = pxr_dir / (doc["checksums"]["wav"].removeprefix("sha256:") + ".pxr")
            code, out = _run(
                capsys,
                project,
                "--json",
                "recognise",
                str(pxr),
                "--dict",
                str(project / "dicts" / "fx.pxrdict"),
                "--rule",
                str(rule_path),
            )
            assert code == 0
            outcomes.append(json.loads(out)["outcome"])
    assert "recognised" in outcomes


def test_rule_for_another_matcher_exits_2(
    project: Path, rule_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pxr = next((project / "data" / "corpus" / "pxr").glob("*.pxr"))
    code, out = _run(
        capsys,
        project,
        "--json",
        "recognise",
        str(pxr),
        "--dict",
        str(project / "dicts" / "fx.pxrdict"),
        "--rule",
        str(rule_path),
        "--matcher",
        "pare-segmean-v1",
    )
    assert code == 2
    assert json.loads(out)["refusal"]["code"] == "E-REJECT-MISMATCH"
