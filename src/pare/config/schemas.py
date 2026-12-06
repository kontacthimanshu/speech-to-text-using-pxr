"""Project configuration schema (``pare.toml``); unknown keys are refused (FR-047)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from pare.config.limits import Limits


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class NetworkConfig(_Strict):
    #: Network-capable providers and downloads are refused unless this is true AND the CLI was
    #: given --allow-network (research R-016).
    enabled: bool = False


class PathsConfig(_Strict):
    """All paths are relative in the file and resolved against the config file's directory."""

    data_root: Path = Path("data")
    cache_root: Path = Path("data/cache")
    fixtures_root: Path = Path("fixtures")
    configs_root: Path = Path("configs")


class PxrConfig(_Strict):
    #: Default codec backend. Chosen by the project owner in docs/decisions/0001 (option A/B).
    backend: Literal["native", "reference"] = "native"
    #: Optional relative path to the built cssimg CLI; default is the pinned build location.
    cssimg_cli: Path | None = None
    reference_timeout_s: float = Field(default=120.0, gt=0)


class FeaturesConfig(_Strict):
    config_id: str = "pare-logmel-ref-v1"


class RetentionConfig(_Strict):
    default_policy: Literal["retain", "delete_after_features"] = "retain"


class ProviderConfig(_Strict):
    """Local synthesis engine settings (credentials are never configuration; FR-020)."""

    executable: str | None = None
    model_dir: Path | None = None
    timeout_s: float = Field(default=30.0, gt=0)
    network: bool = False


class RecognitionLimits(_Strict):
    """Resource limits for recognition (FR-216); exceeding one is an ``E-LIMIT-*`` refusal."""

    max_templates: int = Field(default=20000, gt=0)
    max_dict_bytes: int = Field(default=536870912, gt=0)
    max_input_s: float = Field(default=10.0, gt=0)
    max_dtw_cells: int = Field(default=1500000000, gt=0)


class RecognitionConfig(_Strict):
    """Defaults for ``pare recognise`` and the recognition library (increment 002)."""

    vocabulary: str = "phase2-v1"
    #: Relative path to the default ``.pxrdict`` directory (None: must be given explicitly).
    dictionary: Path | None = None
    #: Relative path to the default frozen rejection rule (None: no rule, never ``recognised``).
    rejection_rule: Path | None = None
    matcher: str = "pare-dtw-slope2-v1"
    limits: RecognitionLimits = RecognitionLimits()


class ProjectConfig(_Strict):
    limits: Limits = Limits()
    network: NetworkConfig = NetworkConfig()
    paths: PathsConfig = PathsConfig()
    pxr: PxrConfig = PxrConfig()
    features: FeaturesConfig = FeaturesConfig()
    retention: RetentionConfig = RetentionConfig()
    providers: dict[str, ProviderConfig] = Field(default_factory=dict)
    recognition: RecognitionConfig = RecognitionConfig()
    #: Directory the config was loaded from (None for in-memory defaults).
    base_dir: Path | None = None
