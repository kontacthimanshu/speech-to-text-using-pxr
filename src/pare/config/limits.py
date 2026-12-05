"""Resource limits applied before any large allocation (research R-014, NFR-005)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

MiB = 1024 * 1024


class Limits(BaseModel):
    """Phase 1 defaults; configurable and recorded with every conversion."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_wav_bytes: int = Field(default=64 * MiB, gt=0)
    max_duration_s: float = Field(default=40.0, gt=0)
    max_channels: int = Field(default=8, ge=1)
    min_sample_rate_hz: int = Field(default=8000, ge=1)
    max_sample_rate_hz: int = Field(default=192000, ge=1)
    max_work_bytes: int = Field(default=512 * MiB, gt=0)
    pxr_max_dimension: int = Field(default=4096, ge=1)
    pxr_max_bytes: int = Field(default=16 * MiB, gt=0)
    max_jobs: int = Field(default=8, ge=1)
