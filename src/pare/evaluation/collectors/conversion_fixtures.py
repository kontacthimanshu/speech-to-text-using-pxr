"""SC-102: every declared valid WAV converts; every declared malformed/oversized WAV is refused
with its declared code."""

from __future__ import annotations

from typing import Any

from pare.evaluation.collectors.base import CollectContext, Evidence, rate

NAME = "conversion_fixtures"


def collect(ctx: CollectContext) -> Evidence:
    valid = ctx.conversions("a")
    malformed = ctx.malformed_conversions()
    expected = ctx.malformed_expectations()
    outcomes: list[dict[str, Any]] = []
    for c in valid:
        ok = c.code is None and c.record is not None and c.record.status == "succeeded"
        outcomes.append(
            {"file": c.name, "expected": "succeeded", "got": c.code or "succeeded", "ok": ok}
        )
    for c in malformed:
        ok = c.code == expected[c.name]
        outcomes.append(
            {"file": c.name, "expected": expected[c.name], "got": c.code or "succeeded", "ok": ok}
        )
    good = sum(o["ok"] for o in outcomes)
    failures = [o for o in outcomes if not o["ok"]]
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={"fixture_outcome_rate": rate(good, len(outcomes))},
        evidence=["fixtures/signals", "fixtures/wav-malformed"],
        details={"valid": len(valid), "malformed": len(malformed), "failures": failures},
    )
