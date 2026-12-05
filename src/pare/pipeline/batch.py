"""Deterministic, bounded, cancellable batch conversion (contracts/cli.md ``convert-batch``)."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pare.config.schemas import ProjectConfig
from pare.errors import ConfigError, PareError, VerificationError
from pare.pipeline.cancel import CancelToken
from pare.pipeline.convert import ConversionRecord, convert
from pare.provenance.store import write_bytes_atomic

PathLike = str | os.PathLike[str]


@dataclass
class BatchItem:
    path: str
    status: str  # succeeded | refused | failed | error | cancelled
    refusal: dict[str, Any] | None = None
    record: ConversionRecord | None = None

    def to_json(self) -> dict[str, Any]:
        rec = self.record
        return {
            "path": self.path,
            "status": self.status,
            "refusal": self.refusal,
            "pxr_sha256": rec.pxr_sha256 if rec else None,
            "sidecar_sha256": rec.sidecar_sha256 if rec else None,
            "float_npy_sha256": rec.float_npy_sha256 if rec else None,
            "timings_ms": rec.timings_ms if rec else None,
        }


@dataclass
class BatchReport:
    items: list[BatchItem] = field(default_factory=list)
    exit_code: int = 0
    report_path: str | None = None

    @property
    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for item in self.items:
            out[item.status] = out.get(item.status, 0) + 1
        return out


def _exit_code(items: list[BatchItem]) -> int:
    statuses = {i.status for i in items}
    if statuses <= {"succeeded"}:
        return 0
    if "cancelled" in statuses:
        return 6
    if "failed" in statuses:
        return 1
    if "refused" in statuses:
        return 2
    return 5


def _one(
    path: Path,
    out_dir: Path,
    cfg: ProjectConfig,
    cancel: CancelToken | None,
    kwargs: dict[str, Any],
) -> BatchItem:
    if cancel is not None and cancel.cancelled:
        return BatchItem(str(path), "cancelled")
    try:
        record = convert(path, out_dir, cfg, cancel=cancel, **kwargs)
    except VerificationError as exc:
        return BatchItem(str(path), "failed", exc.to_dict(), getattr(exc, "record", None))
    except PareError as exc:
        status = (
            "cancelled"
            if exc.code == "E-CANCELLED"
            else ("refused" if exc.exit_code in (2, 4) else "error")
        )
        return BatchItem(str(path), status, exc.to_dict(), getattr(exc, "record", None))
    except Exception as exc:  # an unexpected failure of one item never aborts the batch
        return BatchItem(str(path), "error", {"code": "E-INTERNAL", "message": repr(exc)})
    return BatchItem(str(path), "succeeded", None, record)


def convert_batch(
    items: Iterable[PathLike],
    out_dir: PathLike,
    cfg: ProjectConfig,
    *,
    jobs: int = 1,
    cancel: CancelToken | None = None,
    report_path: PathLike | None = None,
    on_item: Callable[[BatchItem], None] | None = None,
    **convert_kwargs: Any,
) -> BatchReport:
    """Convert ``items`` in sorted path order with at most ``jobs`` workers."""
    if not 1 <= jobs <= cfg.limits.max_jobs:
        raise ConfigError(
            "E-ARGS",
            "jobs outside the allowed range",
            field="jobs",
            found=jobs,
            required=f"1..{cfg.limits.max_jobs}",
        )
    paths = sorted((Path(p) for p in items), key=lambda p: str(p))
    target = Path(out_dir)
    results: list[BatchItem] = []
    if jobs == 1:
        for path in paths:
            item = _one(path, target, cfg, cancel, convert_kwargs)
            results.append(item)
            if on_item is not None:
                on_item(item)
    else:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = [pool.submit(_one, p, target, cfg, cancel, convert_kwargs) for p in paths]
            for future in futures:
                item = future.result()
                results.append(item)
                if on_item is not None:
                    on_item(item)
    report = BatchReport(results, _exit_code(results))
    if report_path is not None:
        lines = "".join(json.dumps(i.to_json(), sort_keys=True) + "\n" for i in results)
        write_bytes_atomic(Path(report_path), lines.encode("utf-8"), force=True)
        report.report_path = str(report_path)
    return report
