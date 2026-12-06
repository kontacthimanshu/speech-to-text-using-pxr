"""Load ``pare.toml``: relative paths only, no credentials, no unknown keys (FR-047, FR-020)."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from pydantic import ValidationError

from pare.config.schemas import ProjectConfig
from pare.errors import ConfigError

_SECRET_KEY = re.compile(r"(key|secret|token|password|credential)", re.IGNORECASE)
#: Keys that look secret-like but are not credentials.
_ALLOWED_KEYS: frozenset[str] = frozenset()

_PATH_FIELDS = {
    ("paths", "data_root"),
    ("paths", "cache_root"),
    ("paths", "fixtures_root"),
    ("paths", "configs_root"),
    ("pxr", "cssimg_cli"),
    ("recognition", "dictionary"),
    ("recognition", "rejection_rule"),
}


def is_absolute_like(value: str) -> bool:
    """True for POSIX absolute, Windows drive/UNC paths - on any host OS."""
    return (
        PurePosixPath(value).is_absolute()
        or PureWindowsPath(value).is_absolute()
        or bool(PureWindowsPath(value).drive)
        or value.startswith(("\\", "/"))
    )


def _reject_secrets(node: Any, trail: str = "") -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            where = f"{trail}.{key}" if trail else str(key)
            if _SECRET_KEY.search(str(key)) and key not in _ALLOWED_KEYS:
                raise ConfigError(
                    "E-CONFIG-SECRET",
                    "credentials must come from the environment, never from configuration",
                    field=where,
                    found="credential-like key",
                    required="no key/secret/token/password fields",
                )
            _reject_secrets(value, where)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            _reject_secrets(value, f"{trail}[{index}]")


def _resolve_paths(raw: dict[str, Any], base: Path) -> None:
    for section, key in _PATH_FIELDS:
        table = raw.get(section)
        if not isinstance(table, dict) or key not in table:
            continue
        value = table[key]
        if not isinstance(value, str):
            continue
        if is_absolute_like(value):
            raise ConfigError(
                "E-CONFIG-INVALID",
                "configuration paths must be relative to the config file",
                field=f"{section}.{key}",
                found=value,
                required="relative path",
            )
        table[key] = (base / value).resolve()
    recognition = raw.get("recognition")
    if isinstance(recognition, dict) and isinstance(recognition.get("vocabulary"), str):
        # A vocabulary is an id (packaged data) or a .toml path relative to the config file.
        value = recognition["vocabulary"]
        if value.endswith(".toml") and not is_absolute_like(value):
            recognition["vocabulary"] = str((base / value).resolve())
    for name, provider in (raw.get("providers") or {}).items():
        if isinstance(provider, dict) and isinstance(provider.get("model_dir"), str):
            value = provider["model_dir"]
            if is_absolute_like(value):
                raise ConfigError(
                    "E-CONFIG-INVALID",
                    "provider model_dir must be relative",
                    field=f"providers.{name}.model_dir",
                    found=value,
                    required="relative path",
                )
            provider["model_dir"] = (base / value).resolve()


def load_config(path: Path | str | None = None) -> ProjectConfig:
    """Load a project config; ``None`` returns defaults resolved against the current directory."""
    if path is None:
        candidate = Path.cwd() / "pare.toml"
        if candidate.is_file():
            path = candidate
        else:
            return config_from_dict({}, Path.cwd())
    file = Path(path)
    try:
        raw = tomllib.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError("E-CONFIG-INVALID", "config file not found", found=file.name) from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError("E-CONFIG-INVALID", f"invalid TOML: {exc}", found=file.name) from exc
    return config_from_dict(raw, file.resolve().parent)


def config_from_dict(raw: dict[str, Any], base: Path) -> ProjectConfig:
    _reject_secrets(raw)
    raw = {k: (dict(v) if isinstance(v, dict) else v) for k, v in raw.items()}
    if isinstance(raw.get("providers"), dict):
        raw["providers"] = {k: dict(v) for k, v in raw["providers"].items()}
    raw.setdefault("paths", {})
    for key in ("data_root", "cache_root", "fixtures_root", "configs_root"):
        raw["paths"].setdefault(key, str(_default_path(key)))
    _resolve_paths(raw, base)
    raw["base_dir"] = base
    try:
        return ProjectConfig.model_validate(raw)
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise ConfigError(
            "E-CONFIG-INVALID", first["msg"], field=where, found=first.get("input")
        ) from exc


def _default_path(key: str) -> Path:
    return {
        "data_root": Path("data"),
        "cache_root": Path("data/cache"),
        "fixtures_root": Path("fixtures"),
        "configs_root": Path("configs"),
    }[key]
