"""T036 - every malformed PXR fixture is refused with its declared code (PXR1 §7, profile §4)."""

from __future__ import annotations

import json
import tracemalloc
from pathlib import Path

import pytest

from pare.errors import PxrRefused
from pare.pxr import PxrLimits
from pare.pxr.acoustic import decode_acoustic_document

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "pxr-malformed"
MANIFEST: dict[str, str] = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))


def test_every_rule_has_a_fixture() -> None:
    rules = {code.split("/")[1] for code in MANIFEST.values() if "/" in code}
    assert rules == {f"R-{n:02d}" for n in range(1, 18)}


@pytest.mark.parametrize(("name", "expected"), sorted(MANIFEST.items()))
def test_refused_with_declared_code(name: str, expected: str) -> None:
    code, _, rule = expected.partition("/")
    with pytest.raises(PxrRefused) as info:
        decode_acoustic_document((FIXTURES / name).read_bytes(), PxrLimits())
    assert info.value.code == code, info.value.message
    if rule:
        assert info.value.rule == rule, info.value.message
        assert info.value.to_dict()["rule"] == rule
    assert info.value.found is not None
    assert info.value.required is not None


@pytest.mark.parametrize(
    "name", ["r12-hostile-repeat.pxr", "r13-too-few-cells.pxr", "r15-unclassifiable-token.pxr"]
)
def test_refusal_names_position(name: str) -> None:
    with pytest.raises(PxrRefused) as info:
        decode_acoustic_document((FIXTURES / name).read_bytes(), PxrLimits())
    assert "byte" in info.value.message


def test_hostile_repeat_refused_cheaply() -> None:
    data = (FIXTURES / "r12-hostile-repeat.pxr").read_bytes()
    tracemalloc.start()
    try:
        with pytest.raises(PxrRefused):
            decode_acoustic_document(data, PxrLimits())
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 1024 * 1024


def test_size_limit_checked_first() -> None:
    with pytest.raises(PxrRefused) as info:
        decode_acoustic_document(b"PXR1\n1,80\nRGB\n*80:000000", PxrLimits(max_bytes=10))
    assert info.value.code == "E-PXR-DIMENSION"
