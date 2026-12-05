"""T014 - no ASR or pretrained-speech dependency may enter the runtime (Principle II, R-016)."""

from __future__ import annotations

import importlib
import pkgutil
import sys
import tomllib
from pathlib import Path

import pare
from pare.guards.forbidden import FORBIDDEN_MODULES, FORBIDDEN_PACKAGES


def _locked_package_names(lock: Path) -> set[str]:
    data = tomllib.loads(lock.read_text(encoding="utf-8"))
    return {pkg["name"].lower().replace("_", "-") for pkg in data.get("package", [])}


def test_lock_file_has_no_forbidden_package(repo_root: Path) -> None:
    names = _locked_package_names(repo_root / "uv.lock")
    assert names, "uv.lock lists no packages"
    clash = names & {p.lower().replace("_", "-") for p in FORBIDDEN_PACKAGES}
    assert not clash, f"forbidden ASR/pretrained-speech packages in uv.lock: {sorted(clash)}"


def test_runtime_dependencies_are_the_declared_minimal_set(repo_root: Path) -> None:
    project = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))
    runtime = {dep.split("==")[0].split(">")[0] for dep in project["project"]["dependencies"]}
    assert runtime == {"numpy", "scipy", "pydantic", "psutil"}


def test_importing_every_pare_module_imports_nothing_forbidden() -> None:
    for info in pkgutil.walk_packages(pare.__path__, prefix="pare."):
        if info.name.startswith("pare.viz"):
            # viz is an optional extra (matplotlib); it is still checked when installed.
            try:
                importlib.import_module(info.name)
            except ModuleNotFoundError:
                continue
        else:
            importlib.import_module(info.name)
    loaded = {name.split(".")[0] for name in sys.modules}
    clash = loaded & set(FORBIDDEN_MODULES)
    assert not clash, f"pare imports forbidden modules: {sorted(clash)}"
