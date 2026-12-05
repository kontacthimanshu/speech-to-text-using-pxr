"""Location of the repository's ``configs/`` tree (overridable per call)."""

from __future__ import annotations

from pathlib import Path


def configs_root() -> Path:
    repo = Path(__file__).resolve().parents[3] / "configs"
    return repo if repo.is_dir() else Path.cwd() / "configs"
