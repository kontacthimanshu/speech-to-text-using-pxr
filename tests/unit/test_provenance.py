"""T011 - hashing, canonical JSON and the atomic content store."""

from __future__ import annotations

import hashlib
import re
from decimal import Decimal
from pathlib import Path

import pytest

from pare.errors import PareError
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes, sha256_file
from pare.provenance.store import ContentStore

HASH_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


def test_sha256_format_and_value(tmp_path: Path) -> None:
    data = b"PXR1\n1,1\nRGB\n000000"
    expected = "sha256:" + hashlib.sha256(data).hexdigest()
    assert sha256_bytes(data) == expected
    assert HASH_RE.match(expected)
    f = tmp_path / "x.bin"
    f.write_bytes(data)
    assert sha256_file(f) == expected


def test_canonical_json_is_byte_stable() -> None:
    obj = {"b": 1, "a": {"z": [1, 2], "y": Decimal("0.987500")}, "c": "é"}
    first = canonical_json(obj)
    assert first == canonical_json({"c": "é", "a": {"y": Decimal("0.987500"), "z": [1, 2]}, "b": 1})
    text = first.decode("utf-8")
    assert text.endswith("}\n") and "\r" not in text
    assert text.index('"a"') < text.index('"b"') < text.index('"c"')
    assert '"y": "0.987500"' in text
    assert '\n  "a": {' in text


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_canonical_json_rejects_non_finite(bad: float) -> None:
    with pytest.raises(ValueError):
        canonical_json({"x": bad})


def test_store_writes_atomically_and_refuses_overwrite(tmp_store: Path) -> None:
    store = ContentStore(tmp_store)
    path = store.put("pxr/a.pxr", b"one")
    assert path.read_bytes() == b"one"
    assert path.parent == tmp_store / "pxr"
    with pytest.raises(PareError) as info:
        store.put("pxr/a.pxr", b"two")
    assert info.value.code == "E-STORE-EXISTS"
    assert path.read_bytes() == b"one"
    store.put("pxr/a.pxr", b"two", force=True)
    assert path.read_bytes() == b"two"


def test_store_leaves_no_partial_file_on_failure(tmp_store: Path) -> None:
    store = ContentStore(tmp_store)

    def exploding() -> bytes:
        raise RuntimeError("producer failed")

    with pytest.raises(RuntimeError):
        store.put_from("x/b.bin", exploding)
    assert not (tmp_store / "x" / "b.bin").exists()
    leftovers = [p for p in tmp_store.rglob("*") if p.is_file()]
    assert leftovers == []


def test_store_refuses_paths_outside_root(tmp_store: Path) -> None:
    store = ContentStore(tmp_store)
    for bad in ("../escape.bin", "/abs.bin", "a/../../b.bin"):
        with pytest.raises(PareError):
            store.put(bad, b"x")


def test_store_reads_hashes_and_deletes(tmp_store: Path) -> None:
    store = ContentStore(tmp_store)
    store.put("a/b.bin", b"abc")
    assert store.exists("a/b.bin")
    assert store.read("a/b.bin") == b"abc"
    assert store.sha256("a/b.bin") == sha256_bytes(b"abc")
    store.delete("a/b.bin")
    assert not store.exists("a/b.bin")
