"""T009 - structured refusals and the error hierarchy (contracts/cli.md §3-§4)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from pare import errors
from pare.errors import (
    AudioRefused,
    BundleRefused,
    ConfigError,
    GateError,
    NetworkDisabledError,
    PareError,
    PermanentProviderError,
    ProviderError,
    PxrRefused,
    QuantizeRefused,
    QuotaExceeded,
    RetentionRefused,
    SidecarRefused,
    TransientProviderError,
    VerificationError,
    exit_code_for,
)

SPEC_DIR = Path(__file__).resolve().parents[2] / "specs" / "001-pare-acoustic-recognition"

REFUSALS = [
    (AudioRefused, "E-AUDIO-TRUNCATED"),
    (QuantizeRefused, "E-QUANT-NONFINITE"),
    (PxrRefused, "E-PXR-SYNTAX"),
    (PxrRefused, "E-PNG-UNSUPPORTED"),
    (SidecarRefused, "E-SIDECAR-MISMATCH"),
    (RetentionRefused, "E-RETENTION-DELETED"),
    (BundleRefused, "E-BUNDLE-HASH"),
]


@pytest.mark.parametrize(("cls", "code"), REFUSALS)
def test_refusal_carries_structured_fields(cls: type[PareError], code: str) -> None:
    err = cls(code, "something is wrong", field="header", found="X", required="Y")
    assert isinstance(err, PareError)
    assert (err.code, err.message, err.field, err.found, err.required) == (
        code,
        "something is wrong",
        "header",
        "X",
        "Y",
    )
    payload = err.to_dict()
    assert set(payload) >= {"code", "message", "field", "found", "required"}
    assert json.loads(json.dumps(payload)) == payload
    assert exit_code_for(err) == 2


def test_pxr_refusal_names_the_pxr1_rule() -> None:
    err = PxrRefused("E-PXR-SYNTAX", "repeat too long", rule="R-12")
    assert err.rule == "R-12"
    assert err.to_dict()["rule"] == "R-12"


def test_unknown_code_is_rejected() -> None:
    with pytest.raises(ValueError, match="unknown refusal code"):
        AudioRefused("E-NOT-A-CODE", "x")


def test_exit_codes_per_cli_contract() -> None:
    assert exit_code_for(VerificationError("E-VERIFY-MISMATCH", "differs")) == 1
    assert exit_code_for(ConfigError("E-CONFIG-INVALID", "bad")) == 4
    assert exit_code_for(QuotaExceeded("E-PROVIDER-QUOTA", "quota")) == 6
    assert exit_code_for(NetworkDisabledError("E-NETWORK-DISABLED", "offline")) == 7
    assert exit_code_for(GateError("E-GATE-CONFIG", "bad gate")) == 5
    assert exit_code_for(RuntimeError("boom")) == 5
    assert issubclass(TransientProviderError, ProviderError)
    assert issubclass(PermanentProviderError, ProviderError)
    assert issubclass(QuotaExceeded, ProviderError)


def _codes_in(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    codes = set(re.findall(r"`(E-[A-Z]+(?:-[A-Z]+)*)`", text))
    return {c for c in codes if not c.endswith("-")}


def test_every_contract_code_is_registered() -> None:
    contract_codes = _codes_in(SPEC_DIR / "contracts" / "acoustic-pxr-profile.md") | _codes_in(
        SPEC_DIR / "contracts" / "cli.md"
    )
    assert contract_codes, "contracts list no refusal codes"
    missing = contract_codes - set(errors.KNOWN_CODES)
    assert not missing, f"codes named in contracts but not registered: {sorted(missing)}"


SPEC_002 = Path(__file__).resolve().parents[2] / "specs" / "002-enrolled-word-recognition"


def test_every_increment_002_contract_code_is_registered() -> None:
    codes: set[str] = set()
    for path in sorted((SPEC_002 / "contracts").glob("*.md")):
        codes |= _codes_in(path)
    codes |= _codes_in(SPEC_002 / "data-model.md")
    assert {"E-VOCAB-HOMOPHONE", "E-DICT-HASH", "E-LIMIT-DTW"} <= codes
    missing = codes - set(errors.KNOWN_CODES)
    assert not missing, f"increment 002 codes not registered: {sorted(missing)}"


def test_increment_002_refusals_exit_2() -> None:
    for cls in (errors.VocabularyRefused, errors.DictionaryRefused, errors.RecognitionRefused):
        assert issubclass(cls, errors.RefusedInput)
        assert cls.exit_code == 2
