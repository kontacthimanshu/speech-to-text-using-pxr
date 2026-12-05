"""T010 - project configuration loading and default limits (research R-014, FR-047)."""

from __future__ import annotations

from pathlib import Path

import pytest

from pare.config.limits import Limits
from pare.config.loader import load_config
from pare.errors import ConfigError

MiB = 1024 * 1024


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "pare.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_default_limits_match_research_r014() -> None:
    lim = Limits()
    assert lim.max_wav_bytes == 64 * MiB
    assert lim.max_duration_s == 40.0
    assert lim.max_channels == 8
    assert (lim.min_sample_rate_hz, lim.max_sample_rate_hz) == (8000, 192000)
    assert lim.max_work_bytes == 512 * MiB
    assert lim.pxr_max_dimension == 4096
    assert lim.pxr_max_bytes == 16 * MiB
    assert lim.max_jobs == 8


def test_empty_config_gives_defaults(tmp_path: Path) -> None:
    cfg = load_config(_write(tmp_path, ""))
    assert cfg.limits == Limits()
    assert cfg.network.enabled is False
    assert cfg.pxr.backend == "native"


def test_relative_paths_resolve_against_config_dir(tmp_path: Path) -> None:
    sub = tmp_path / "proj"
    sub.mkdir()
    cfg = load_config(_write(sub, '[paths]\ndata_root = "store"\n'))
    assert cfg.paths.data_root == (sub / "store").resolve()


@pytest.mark.parametrize("absolute", ["C:/data", "/var/data", "\\\\server\\share"])
def test_absolute_paths_are_refused(tmp_path: Path, absolute: str) -> None:
    with pytest.raises(ConfigError) as info:
        load_config(_write(tmp_path, f'[paths]\ndata_root = "{absolute}"\n'))
    assert info.value.code == "E-CONFIG-INVALID"


def test_unknown_keys_are_refused(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        load_config(_write(tmp_path, "[limits]\nmax_wavs = 3\n"))
    with pytest.raises(ConfigError):
        load_config(_write(tmp_path, "[nonsense]\nx = 1\n"))


@pytest.mark.parametrize(
    "text",
    [
        '[providers.cloud]\napi_key = "abc"\n',
        '[providers.cloud]\nclient_secret = "abc"\n',
        '[network]\nauth_token = "abc"\n',
    ],
)
def test_credentials_are_never_accepted(tmp_path: Path, text: str) -> None:
    with pytest.raises(ConfigError) as info:
        load_config(_write(tmp_path, text))
    assert info.value.code == "E-CONFIG-SECRET"


def test_invalid_toml_is_a_config_error(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        load_config(_write(tmp_path, "[limits\n"))


def test_limits_can_be_tightened(tmp_path: Path) -> None:
    cfg = load_config(_write(tmp_path, "[limits]\nmax_duration_s = 10.0\nmax_jobs = 2\n"))
    assert cfg.limits.max_duration_s == 10.0
    assert cfg.limits.max_jobs == 2


def test_backend_choice_is_configuration(tmp_path: Path) -> None:
    cfg = load_config(_write(tmp_path, '[pxr]\nbackend = "reference"\n'))
    assert cfg.pxr.backend == "reference"
    with pytest.raises(ConfigError):
        load_config(_write(tmp_path, '[pxr]\nbackend = "other"\n'))


def test_repo_default_config_loads(repo_root: Path) -> None:
    cfg = load_config(repo_root / "pare.toml")
    assert cfg.network.enabled is False
    assert cfg.paths.data_root == (repo_root / "data").resolve()
