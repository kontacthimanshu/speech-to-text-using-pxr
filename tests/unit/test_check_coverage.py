"""T016 - per-package coverage thresholds (research R-018, SC-070)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "check_coverage.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("check_coverage", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_coverage"] = module
    spec.loader.exec_module(module)
    return module


CORE = [
    "pxr",
    "features",
    "audio",
    "quantize",
    "pipeline",
    "evaluation",
    "vocabulary",
    "dictionary",
    "matching",
    "recognition",
]


def _file(lines: int, covered: int, branches: int, covered_branches: int) -> dict[str, Any]:
    return {
        "summary": {
            "num_statements": lines,
            "covered_lines": covered,
            "num_branches": branches,
            "covered_branches": covered_branches,
        }
    }


def _report(overrides: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    files = {f"src/pare/{pkg}/mod.py": _file(100, 95, 20, 18) for pkg in CORE}
    files["src/pare/corpus/mod.py"] = _file(100, 90, 10, 9)
    files.update(overrides or {})
    return {"files": files}


def _run(tmp_path: Path, report: dict[str, Any]) -> int:
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    result: int = _load().main([str(path)])
    return result


def test_passes_when_all_thresholds_met(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _run(tmp_path, _report()) == 0
    out = capsys.readouterr().out
    for pkg in CORE:
        assert f"pare.{pkg}" in out


@pytest.mark.parametrize("pkg", CORE)
def test_fails_when_core_line_below_90(tmp_path: Path, pkg: str) -> None:
    assert _run(tmp_path, _report({f"src/pare/{pkg}/mod.py": _file(100, 89, 20, 20)})) == 1


def test_fails_when_core_branch_below_85(tmp_path: Path) -> None:
    assert _run(tmp_path, _report({"src/pare/pxr/mod.py": _file(100, 100, 20, 16)})) == 1


def test_fails_when_project_line_below_85(tmp_path: Path) -> None:
    low = {f"src/pare/corpus/m{i}.py": _file(100, 50, 0, 0) for i in range(6)}
    assert _run(tmp_path, _report(low)) == 1


def test_windows_paths_are_recognised(tmp_path: Path) -> None:
    report = _report()
    report["files"] = {k.replace("/", "\\"): v for k, v in report["files"].items()}
    assert _run(tmp_path, report) == 0


def test_missing_core_package_fails(tmp_path: Path) -> None:
    report = _report()
    del report["files"]["src/pare/quantize/mod.py"]
    assert _run(tmp_path, report) == 1


def test_core_packages_include_phase2_recognition_modules() -> None:
    """Increment 002 (T002): the recognition packages are held to the core thresholds."""
    assert list(_load().CORE_PACKAGES) == CORE
