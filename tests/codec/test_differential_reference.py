"""T040 - native vs pinned reference cssimg (marker ``reference``; BLOCKED without .NET)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from pare.pxr import PxrLimits, get_codec
from pare.pxr.native.decoder import decode_pxr
from pare.pxr.native.writer import encode_pxr

pytestmark = pytest.mark.reference

_spec = importlib.util.spec_from_file_location(
    "codec_corpus", Path(__file__).with_name("matrix_corpus.py")
)
assert _spec is not None and _spec.loader is not None
_corpus = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_corpus)

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "fixtures" / "pxr-golden"
ARTIFACTS = ROOT / "artifacts" / "codec"


def _cases() -> list[tuple[str, np.ndarray]]:
    golden = [
        (p.name.removesuffix(".matrix.npy"), np.load(p, allow_pickle=False))
        for p in sorted(GOLDEN.glob("*.matrix.npy"))
    ]
    return golden + [(f"random-{i}", m) for i, m in _corpus.random_matrices()]


def test_native_and_reference_agree() -> None:
    reference = get_codec("reference")
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    records = []
    failures = []
    for name, rgb in _cases():
        native_doc = encode_pxr(rgb, profile="readable")
        reference_doc = reference.encode(rgb, profile="readable")
        encode_equal = native_doc == reference_doc
        reference_decode_equal = bool(
            np.array_equal(reference.decode(native_doc, limits=PxrLimits()), rgb)
        )
        native_decode_equal = bool(np.array_equal(decode_pxr(native_doc, PxrLimits()), rgb))
        ok = encode_equal and reference_decode_equal and native_decode_equal
        if not ok:
            failures.append(name)
        records.append(
            {
                "case": name,
                "shape": list(rgb.shape),
                "pxr_sha256": "sha256:" + hashlib.sha256(native_doc).hexdigest(),
                "encode_byte_identical": encode_equal,
                "reference_decode_exact": reference_decode_equal,
                "native_decode_exact": native_decode_equal,
            }
        )
    text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in records)
    (ARTIFACTS / "differential.jsonl").write_text(text, encoding="utf-8", newline="\n")
    assert len(records) >= 1010
    assert failures == []
