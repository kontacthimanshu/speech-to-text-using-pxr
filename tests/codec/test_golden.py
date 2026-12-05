"""T038 - native codec against the reference-generated golden set (cssimg 876c7ce)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.pxr import PxrLimits
from pare.pxr.native.decoder import decode_pxr
from pare.pxr.native.writer import encode_pxr

GOLDEN = Path(__file__).resolve().parents[2] / "fixtures" / "pxr-golden"
PROVENANCE: dict[str, Any] = json.loads((GOLDEN / "provenance.json").read_text(encoding="utf-8"))
RECORDS = {r["name"]: r for r in PROVENANCE["fixtures"]}


def _sha(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def test_provenance_pins_reference() -> None:
    assert PROVENANCE["cssimg_commit"] == "876c7ce6361732a84136ca0c8383f298a4b4682e"
    assert len(RECORDS) >= 10


@pytest.mark.parametrize("name", sorted(RECORDS))
def test_hashes(name: str) -> None:
    rec = RECORDS[name]
    assert _sha(GOLDEN / rec["pxr"]) == rec["pxr_sha256"]
    assert _sha(GOLDEN / rec["matrix"]) == rec["matrix_sha256"]


@pytest.mark.parametrize("name", sorted(RECORDS))
def test_native_decode_equals_matrix(name: str) -> None:
    matrix = np.load(GOLDEN / f"{name}.matrix.npy", allow_pickle=False)
    decoded = decode_pxr((GOLDEN / f"{name}.pxr").read_bytes(), PxrLimits())
    np.testing.assert_array_equal(decoded, matrix)


@pytest.mark.parametrize("name", sorted(RECORDS))
def test_native_encode_byte_identical(name: str) -> None:
    matrix = np.load(GOLDEN / f"{name}.matrix.npy", allow_pickle=False)
    assert encode_pxr(matrix, profile="readable") == (GOLDEN / f"{name}.pxr").read_bytes()
