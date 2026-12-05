"""T039 - >= 1 000 randomized matrices round-trip exactly through the native codec (SC-101)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from pare.pxr import PxrLimits
from pare.pxr.native.decoder import decode_pxr
from pare.pxr.native.writer import encode_pxr

_spec = importlib.util.spec_from_file_location(
    "codec_corpus", Path(__file__).with_name("matrix_corpus.py")
)
assert _spec is not None and _spec.loader is not None
_corpus = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_corpus)

ARTIFACTS = Path(__file__).resolve().parents[2] / "artifacts" / "codec"


def test_randomized_corpus_round_trips() -> None:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    records = []
    failures = 0
    for index, rgb in _corpus.random_matrices():
        doc = encode_pxr(rgb, profile="readable")
        ok = bool(np.array_equal(decode_pxr(doc, PxrLimits()), rgb))
        failures += not ok
        records.append(
            {
                "index": index,
                "shape": list(rgb.shape),
                "matrix_sha256": "sha256:" + hashlib.sha256(rgb.tobytes()).hexdigest(),
                "pxr_sha256": "sha256:" + hashlib.sha256(doc).hexdigest(),
                "result": "exact" if ok else "mismatch",
            }
        )
    lines = "".join(json.dumps(r, sort_keys=True) + "\n" for r in records)
    (ARTIFACTS / "roundtrip.jsonl").write_text(lines, encoding="utf-8", newline="\n")
    assert len(records) >= 1000
    assert failures == 0


shapes = st.tuples(st.integers(1, 12), st.integers(1, 60), st.just(3))


@given(
    arrays(np.uint8, shapes, elements=st.sampled_from([0, 1, 2, 128, 255])),
    st.sampled_from(["readable", "compact"]),
)
def test_hypothesis_round_trip(rgb: np.ndarray, profile: str) -> None:
    doc = encode_pxr(rgb, profile=profile)  # type: ignore[arg-type]
    np.testing.assert_array_equal(decode_pxr(doc, PxrLimits()), rgb)
