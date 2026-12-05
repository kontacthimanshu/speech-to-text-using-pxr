"""SC-104: dimensions and time mapping for every fixture, reconstructed from the PXR and its
sidecar alone (file-access audit proves no WAV or float feature file is read). Durations are
compared with the exact ``samples / 16000`` value within the sidecar's 6-decimal quantization."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

from pare.evaluation.collectors.base import CollectContext, Evidence, data_files_opened, rate
from pare.guards.file_audit import record_opens
from pare.pipeline import reconstruct

NAME = "timing"


def collect(ctx: CollectContext) -> Evidence:
    expected = ctx.signal_expectations()
    rows: list[dict[str, Any]] = []
    for c in ctx.conversions("a"):
        spec = expected[c.name]
        if c.record is None or c.record.pxr_path is None or c.record.sidecar_path is None:
            rows.append({"file": c.name, "ok": False, "problem": c.code})
            continue
        pxr, sidecar = Path(c.record.pxr_path), Path(c.record.sidecar_path)
        with record_opens() as opened:
            rec = reconstruct(pxr, sidecar)
        foreign = sorted(set(data_files_opened(opened)) - {pxr.name, sidecar.name})
        ok = (
            rec.gray.shape == (80, spec["n_frames"])
            and rec.timing.n_frames == spec["n_frames"]
            and rec.timing.padded_samples_at_end == spec["padded_samples_at_end"]
            # exact duration is samples/rate; the sidecar stores it to 6 decimals (half-even)
            and abs(rec.original_duration_s - Decimal(spec["samples_16k"]) / Decimal(16000))
            <= Decimal("0.0000005")
            and not foreign
        )
        rows.append(
            {"file": c.name, "ok": ok, "shape": list(rec.gray.shape), "other_files_opened": foreign}
        )
    good = sum(r["ok"] for r in rows)
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={"timing_correct_rate": rate(good, len(rows))},
        evidence=["fixtures/signals/expected.json"],
        details={"rows": rows},
    )
