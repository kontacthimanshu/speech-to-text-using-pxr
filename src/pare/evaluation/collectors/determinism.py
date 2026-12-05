"""SC-105: two independent conversions of every fixture produce identical output hashes."""

from __future__ import annotations

from typing import Any

from pare.evaluation.collectors.base import CollectContext, Evidence, rate

NAME = "determinism"
FIELDS = ("pxr_sha256", "sidecar_sha256", "float_npy_sha256")


def collect(ctx: CollectContext) -> Evidence:
    first = {c.name: c.record for c in ctx.conversions("a")}
    second = {c.name: c.record for c in ctx.conversions("b")}
    rows: list[dict[str, Any]] = []
    for name, a in sorted(first.items()):
        b = second.get(name)
        ok = (
            a is not None
            and b is not None
            and all(getattr(a, f) is not None and getattr(a, f) == getattr(b, f) for f in FIELDS)
        )
        rows.append({"file": name, "ok": ok, "pxr_sha256": getattr(a, "pxr_sha256", None)})
    good = sum(r["ok"] for r in rows)
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={"deterministic_rate": rate(good, len(rows))},
        evidence=["fixtures/signals"],
        details={"rows": rows, "compared": list(FIELDS)},
    )
