"""Versioned acoustic feature configuration (data-model §3-§4)."""

from __future__ import annotations

import tomllib
from functools import cached_property
from importlib import resources
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from pare.errors import ConfigError
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes


class GrayscaleMapping(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    mapping_id: str = "pare-gray-fixed-v1"
    db_min: float = -100.0
    db_max: float = 0.0
    levels: int = Field(default=256, ge=2, le=256)
    rounding: Literal["half_even"] = "half_even"
    channels: Literal["rgb_equal"] = "rgb_equal"
    alpha: Literal["none"] = "none"

    @model_validator(mode="after")
    def _range(self) -> GrayscaleMapping:
        if not self.db_min < self.db_max:
            raise ValueError("db_min must be below db_max")
        return self


class AcousticFeatureConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    config_id: str
    sample_rate_hz: int = Field(gt=0)
    window: Literal["hann_periodic"]
    win_length: int = Field(gt=0)
    hop_length: int = Field(gt=0)
    n_fft: int = Field(gt=0)
    framing: Literal["no_center_zero_pad_end"]
    power_scaling: Literal["sum_window_squared"]
    mel_scale: Literal["htk"]
    n_mels: int = Field(gt=0, le=4096)
    f_min_hz: float = Field(ge=0)
    f_max_hz: float = Field(gt=0)
    mel_norm: Literal["none"]
    log_floor_power: float = Field(gt=0)
    orientation: Literal["rows=mel_desc,cols=time"]
    cross_platform_atol_db: float = Field(ge=0)
    quantization: GrayscaleMapping

    @model_validator(mode="after")
    def _consistent(self) -> AcousticFeatureConfig:
        if self.win_length > self.n_fft:
            raise ValueError("win_length must be <= n_fft")
        if self.n_fft & (self.n_fft - 1):
            raise ValueError("n_fft must be a power of two")
        if not self.f_min_hz < self.f_max_hz <= self.sample_rate_hz / 2:
            raise ValueError("require f_min < f_max <= sample_rate/2")
        from pare.features.mel import mel_filterbank

        if not (mel_filterbank(self).sum(axis=1) > 0).all():
            raise ValueError("every Mel filter must have nonzero total weight")
        return self

    @cached_property
    def sha256(self) -> str:
        """Hash of the canonical JSON of every field."""
        return sha256_bytes(canonical_json(self.model_dump(mode="json")))


def _parse(raw: dict[str, object], source: str) -> AcousticFeatureConfig:
    try:
        return AcousticFeatureConfig.model_validate(raw)
    except ValidationError as exc:
        first = exc.errors()[0]
        raise ConfigError(
            "E-FEATURE-CONFIG",
            f"invalid feature config {source}: {first['msg']}",
            field=".".join(str(p) for p in first["loc"]),
            found=str(first.get("input"))[:80],
        ) from exc


def _builtin(config_id: str) -> Path | None:
    repo = Path(__file__).resolve().parents[3] / "configs" / "features" / f"{config_id}.toml"
    if repo.is_file():
        return repo
    packaged = resources.files("pare.features").joinpath("data", f"{config_id}.toml")
    return Path(str(packaged)) if packaged.is_file() else None


def load_feature_config(config_id_or_path: str) -> AcousticFeatureConfig:
    """Load a feature config by registered id or by TOML path."""
    path = Path(config_id_or_path)
    if not path.suffix:
        found = _builtin(config_id_or_path)
        if found is None:
            raise ConfigError(
                "E-FEATURE-CONFIG",
                "unknown feature config id",
                found=config_id_or_path,
                required="a registered config id",
            )
        path = found
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(
            "E-FEATURE-CONFIG", f"cannot read feature config: {exc}", found=path.name
        ) from exc
    return _parse(raw, path.name)
