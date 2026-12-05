"""Feature-config validation and loading edge cases (FR-003, FR-047)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from pare.errors import ConfigError
from pare.features import REFERENCE_CONFIG, GrayscaleMapping, TimingMap, load_feature_config

BASE = REFERENCE_CONFIG.model_dump()


def _with(**changes: object) -> dict[str, object]:
    return {**BASE, **changes}


def test_mapping_range_must_be_increasing() -> None:
    with pytest.raises(ValidationError, match="db_min must be below db_max"):
        GrayscaleMapping(db_min=0.0, db_max=0.0)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"win_length": 1024}, "win_length must be <= n_fft"),
        ({"n_fft": 500, "win_length": 400}, "power of two"),
        ({"f_max_hz": 9000.0}, "f_min < f_max"),
        ({"f_min_hz": 8000.0, "f_max_hz": 8000.0}, "f_min < f_max"),
        ({"n_mels": 400, "f_min_hz": 0.0, "f_max_hz": 200.0}, "nonzero total weight"),
    ],
)
def test_inconsistent_configs_rejected(changes: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        type(REFERENCE_CONFIG).model_validate(_with(**changes))


def test_load_by_id_and_by_path(tmp_path: Path) -> None:
    by_id = load_feature_config("pare-logmel-ref-v1")
    assert by_id.sha256 == REFERENCE_CONFIG.sha256
    copy = tmp_path / "copy.toml"
    repo = Path(__file__).resolve().parents[2]
    copy.write_text(
        (repo / "configs" / "features" / "pare-logmel-ref-v1.toml").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    assert load_feature_config(str(copy)).sha256 == REFERENCE_CONFIG.sha256


def test_unknown_id_unreadable_and_invalid(tmp_path: Path) -> None:
    with pytest.raises(ConfigError) as unknown:
        load_feature_config("no-such-config")
    assert unknown.value.code == "E-FEATURE-CONFIG"
    with pytest.raises(ConfigError, match="cannot read"):
        load_feature_config(str(tmp_path / "missing.toml"))
    broken = tmp_path / "broken.toml"
    broken.write_text("n_mels = [", encoding="utf-8")
    with pytest.raises(ConfigError, match="cannot read"):
        load_feature_config(str(broken))
    invalid = tmp_path / "invalid.toml"
    invalid.write_text('config_id = "x"\n', encoding="utf-8")
    with pytest.raises(ConfigError) as info:
        load_feature_config(str(invalid))
    assert info.value.field  # names the first invalid field


def test_timing_map_scalar_accessors() -> None:
    timing = TimingMap(16000, 160, 400, 3, Decimal("0.035"), 159)
    assert timing.frame_start_s(2) == pytest.approx(0.02)
    assert timing.frame_center_s(0) == pytest.approx(0.0125)
    assert list(timing.frame_starts()) == pytest.approx([0.0, 0.01, 0.02])
