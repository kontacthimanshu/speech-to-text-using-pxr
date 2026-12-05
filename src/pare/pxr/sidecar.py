"""Acoustic PXR sidecar ``<stem>.pxr.meta.json`` schema v1 (acoustic-pxr-profile.md §2)."""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from pare.config.loader import is_absolute_like
from pare.errors import SidecarRefused
from pare.features.config import AcousticFeatureConfig, GrayscaleMapping
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes

PROFILE_ID = "pare-acoustic-pxr1-v1"
FRAME_START_FORMULA = "hop_length*t/sample_rate_hz"
FRAME_CENTER_FORMULA = "(hop_length*t+win_length/2)/sample_rate_hz"

_STRICT = ConfigDict(extra="forbid", frozen=True, strict=True)


class PxrSection(BaseModel):
    model_config = _STRICT
    sha256: str
    grammar: Literal["PXR1"]
    pixel_format: Literal["RGB"]
    width: int = Field(ge=1, le=4096)
    height: int = Field(ge=1, le=4096)
    codec_backend: Literal["native", "reference"]
    codec_version: str
    reference_conformance: Literal["verified", "unverified", "blocked"]


class AxesSection(BaseModel):
    model_config = _STRICT
    rows: Literal["mel_band_descending"]
    columns: Literal["time_frame_ascending"]
    row0_mel_index: int = Field(ge=0)


class TimingSection(BaseModel):
    model_config = _STRICT
    sample_rate_hz: int = Field(gt=0)
    hop_length: int = Field(gt=0)
    win_length: int = Field(gt=0)
    n_frames: int = Field(ge=1)
    time_origin_s: str
    frame_start_formula: Literal["hop_length*t/sample_rate_hz"]
    frame_center_formula: Literal["(hop_length*t+win_length/2)/sample_rate_hz"]
    original_duration_s: str
    padded_samples_at_end: int = Field(ge=0)


class QuantizationSection(BaseModel):
    model_config = _STRICT
    in_range_count: int = Field(ge=0)
    below_floor_count: int = Field(ge=0)
    above_ceiling_count: int = Field(ge=0)
    max_abs_error_normalized: float = Field(ge=0)
    mean_abs_error_db: float = Field(ge=0)


class LineageSection(BaseModel):
    model_config = _STRICT
    recording_id: str | None
    wav_sha256: str | None
    pcm16_sha256: str | None
    float_features_sha256: str | None
    pare_version: str
    git_revision: str | None
    env_fingerprint_id: str | None


class Sidecar(BaseModel):
    model_config = _STRICT
    schema_version: Literal[1]
    profile: Literal["pare-acoustic-pxr1-v1"]
    pxr: PxrSection
    axes: AxesSection
    feature_config: dict[str, Any]
    mapping: GrayscaleMapping
    timing: TimingSection
    quantization: QuantizationSection
    lineage: LineageSection

    @field_validator("feature_config")
    @classmethod
    def _identified(cls, value: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(value.get("config_id"), str) or not isinstance(value.get("sha256"), str):
            raise ValueError("feature_config must carry config_id and sha256")
        return value

    @property
    def n_mels(self) -> int:
        return int(self.feature_config.get("n_mels", self.pxr.height))


def _no_absolute_paths(node: Any, trail: str) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            _no_absolute_paths(value, f"{trail}.{key}" if trail else str(key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            _no_absolute_paths(value, f"{trail}[{index}]")
    elif isinstance(node, str) and is_absolute_like(node):
        raise SidecarRefused(
            "E-SIDECAR-SCHEMA",
            "sidecar fields may not contain absolute paths (S-04)",
            field=trail,
            found="absolute path",
            required="relative",
        )


def _reject_constant(name: str) -> Any:
    raise ValueError(f"non-finite JSON number {name}")


def parse_sidecar(data: bytes) -> Sidecar:
    """Parse and validate sidecar bytes; refusals are ``E-SIDECAR-SCHEMA``."""
    try:
        raw = json.loads(data.decode("utf-8"), parse_constant=_reject_constant)
    except (UnicodeDecodeError, ValueError) as exc:
        raise SidecarRefused(
            "E-SIDECAR-SCHEMA",
            f"sidecar is not valid JSON: {exc}",
            field="sidecar",
            found="invalid JSON",
            required="UTF-8 JSON",
        ) from exc
    if not isinstance(raw, dict):
        raise SidecarRefused(
            "E-SIDECAR-SCHEMA",
            "sidecar must be a JSON object",
            field="sidecar",
            found=type(raw).__name__,
            required="object",
        )
    _no_absolute_paths(raw, "")
    try:
        return Sidecar.model_validate(raw)
    except ValidationError as exc:
        first = exc.errors()[0]
        raise SidecarRefused(
            "E-SIDECAR-SCHEMA",
            f"sidecar schema violation: {first['msg']}",
            field=".".join(str(p) for p in first["loc"]),
            found=str(first.get("input"))[:80],
            required="schema_version 1",
        ) from exc


def sidecar_bytes(sidecar: Sidecar) -> bytes:
    """Canonical JSON: sorted keys, two-space indent, LF, trailing newline."""
    return canonical_json(sidecar.model_dump(mode="json"))


def check_binding(sidecar: Sidecar, pxr_bytes: bytes, *, width: int, height: int) -> None:
    """S-01 hash binding and S-02 dimension binding."""
    actual = sha256_bytes(pxr_bytes)
    if actual != sidecar.pxr.sha256:
        raise SidecarRefused(
            "E-SIDECAR-MISMATCH",
            "sidecar does not describe this document (S-01)",
            field="pxr.sha256",
            found=actual,
            required=sidecar.pxr.sha256,
        )
    if (width, height) != (
        sidecar.pxr.width,
        sidecar.pxr.height,
    ) or width != sidecar.timing.n_frames:
        raise SidecarRefused(
            "E-SIDECAR-MISMATCH",
            "sidecar dimensions disagree (S-02)",
            field="pxr.width/height",
            found=f"{width}x{height}",
            required=f"{sidecar.pxr.width}x{sidecar.pxr.height}",
        )


def check_feature_config(sidecar: Sidecar, cfg: AcousticFeatureConfig) -> None:
    """Refuse a sidecar whose feature config id or hash differs from the requested config."""
    found = (sidecar.feature_config["config_id"], sidecar.feature_config["sha256"])
    if found != (cfg.config_id, cfg.sha256):
        raise SidecarRefused(
            "E-SIDECAR-CONFIG-MISMATCH",
            "sidecar feature config differs from the requested config; "
            "artifacts are never silently migrated",
            field="feature_config",
            found=f"{found[0]} {found[1]}",
            required=f"{cfg.config_id} {cfg.sha256}",
        )


def feature_config_record(cfg: AcousticFeatureConfig) -> dict[str, Any]:
    return {**cfg.model_dump(mode="json"), "sha256": cfg.sha256}
