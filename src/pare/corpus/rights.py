"""Rights records (data-model §12, contracts/corpus-manifest.md §4)."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pare.corpus._paths import configs_root
from pare.errors import ConfigError


class RightsRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    rights_id: str = Field(min_length=1)
    kind: Literal["voice_licence", "dataset_licence", "consent"]
    licence_id: str
    attribution: str
    source_url: str
    consent_scope: str | None = None
    retention_policy: Literal["retain", "delete_after_features"] = "retain"
    expires: str | None = None
    rights_status: Literal["approved", "pending", "rejected"] = "pending"

    @property
    def approved(self) -> bool:
        return self.rights_status == "approved"


def load_rights(path: Path | str) -> RightsRecord:
    source = Path(path)
    try:
        return RightsRecord.model_validate(tomllib.loads(source.read_text(encoding="utf-8")))
    except (OSError, tomllib.TOMLDecodeError, ValidationError) as exc:
        raise ConfigError(
            "E-RIGHTS",
            f"invalid rights record: {exc}",
            field=source.name,
            found="rights file",
            required="contracts/corpus-manifest.md §4",
        ) from exc


def load_rights_file(path: Path | str) -> list[RightsRecord]:
    """One record, or several under ``[[records]]`` (one per voice model, Phase 2)."""
    source = Path(path)
    try:
        raw = tomllib.loads(source.read_text(encoding="utf-8"))
        if "records" in raw:
            return [RightsRecord.model_validate(r) for r in raw["records"]]
        return [RightsRecord.model_validate(raw)]
    except (OSError, tomllib.TOMLDecodeError, ValidationError) as exc:
        raise ConfigError(
            "E-RIGHTS",
            f"invalid rights record: {exc}",
            field=source.name,
            found="rights file",
            required="contracts/corpus-manifest.md §4",
        ) from exc


def load_rights_dir(directory: Path | None = None) -> dict[str, RightsRecord]:
    root = directory or configs_root() / "rights"
    files = [p for p in sorted(root.glob("*.toml")) if not p.name.endswith(".template.toml")]
    records = [r for p in files for r in load_rights_file(p)]
    return {r.rights_id: r for r in records}
