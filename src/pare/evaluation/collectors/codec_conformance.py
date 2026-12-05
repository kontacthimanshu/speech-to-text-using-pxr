"""SC-101: exact round trip of >= 1 000 randomized matrices, golden fixtures and the differential
suite against the pinned cssimg reference (written by tests/codec into artifacts/codec)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from pare.evaluation.collectors.base import CollectContext, Evidence, blocked
from pare.evaluation.collectors.base import rate as make_rate
from pare.pxr import PxrLimits
from pare.pxr.native.decoder import decode_pxr

NAME = "codec_conformance"
DIFF_KEYS = ("encode_byte_identical", "reference_decode_exact", "native_decode_exact")


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def collect(ctx: CollectContext) -> Evidence:
    codec = ctx.repo_root / "artifacts" / "codec"
    roundtrip = codec / "roundtrip.jsonl"
    differential = codec / "differential.jsonl"
    if not roundtrip.is_file():
        return blocked(NAME, "artifacts/codec/roundtrip.jsonl missing: run tests/codec first")
    rt = _rows(roundtrip)
    rt_ok = sum(r.get("result") == "exact" for r in rt)
    golden_dir = ctx.fixtures / "pxr-golden"
    golden_ok = golden_total = 0
    for pxr in sorted(golden_dir.glob("*.pxr")):
        golden_total += 1
        expected = np.load(pxr.with_suffix(".matrix.npy"))
        golden_ok += bool(np.array_equal(decode_pxr(pxr.read_bytes(), PxrLimits()), expected))
    diff = _rows(differential) if differential.is_file() else []
    diff_ok = sum(all(r.get(k) for k in DIFF_KEYS) for r in diff)
    numerator = rt_ok + golden_ok + diff_ok
    denominator = len(rt) + golden_total + len(diff)
    evidence = Evidence(
        collector=NAME,
        status="ok",
        metrics={"exact_roundtrip_rate": make_rate(numerator, denominator)},
        evidence=[ctx.rel(roundtrip), ctx.rel(golden_dir)]
        + ([ctx.rel(differential)] if diff else []),
        details={
            "randomized": {"exact": rt_ok, "total": len(rt)},
            "golden": {"exact": golden_ok, "total": golden_total},
            "differential": {"agree": diff_ok, "total": len(diff)},
        },
    )
    if not diff:
        return evidence.model_copy(
            update={
                "status": "blocked",
                "reason": "differential evidence against the pinned cssimg reference is missing "
                "(run pytest -m reference with the reference CLI built)",
            }
        )
    return evidence
