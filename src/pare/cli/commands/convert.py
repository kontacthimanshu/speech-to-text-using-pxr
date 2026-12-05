"""``pare convert`` and ``pare convert-batch``."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pare.cli.output import Result
from pare.errors import ConfigError
from pare.pipeline import convert, convert_batch

if TYPE_CHECKING:
    from pare.cli.main import Context

REPORT_NAME = "convert-batch-report.jsonl"


def register(sub: Any, name: str, help_text: str) -> None:
    parser = sub.add_parser(name, help=help_text)
    parser.add_argument(
        "--out-dir", type=Path, default=Path("out"), help="destination directory (default: ./out)"
    )
    parser.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    if name == "convert":
        parser.add_argument("wav", type=Path)
        parser.add_argument("--feature-config", default=None, help="feature config id or TOML")
        parser.add_argument(
            "--retention", choices=["retain", "delete_after_features"], default=None
        )
        parser.add_argument("--force", action="store_true", help="overwrite existing outputs")
        parser.set_defaults(handler=run_convert)
    else:
        parser.add_argument("source", type=Path, help="directory of .wav files or manifest.jsonl")
        parser.add_argument("--jobs", type=int, default=1, help="parallel workers (<= 8)")
        parser.add_argument("--force", action="store_true")
        parser.set_defaults(handler=run_batch)


def run_convert(ctx: Context) -> Result:
    args = ctx.args
    record = convert(
        args.wav,
        args.out_dir,
        ctx.config,
        feature_config=args.feature_config,
        retention=args.retention,
        force=args.force,
        backend=ctx.backend,
    )
    human = [
        f"converted {args.wav.name} -> {Path(record.pxr_path or '').name} "
        f"({record.n_frames} frames x 80 bands, backend {record.codec_backend})",
        f"pxr {record.pxr_sha256}",
        f"retention {record.retention}",
    ]
    return Result(0, {"status": "ok", "record": record.to_dict()}, human)


def _batch_inputs(source: Path) -> list[Path]:
    if source.is_dir():
        return sorted(source.glob("*.wav"))
    if source.suffix == ".jsonl" and source.is_file():
        paths = []
        for line in source.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            entry = json.loads(line)
            value = entry["path"] if isinstance(entry, dict) else str(entry)
            paths.append(source.parent / value)
        return paths
    raise ConfigError(
        "E-ARGS",
        "convert-batch needs a directory or a .jsonl manifest",
        field="source",
        found=source.name,
        required="dir | manifest.jsonl",
    )


def run_batch(ctx: Context) -> Result:
    args = ctx.args
    report_path = args.out_dir / REPORT_NAME
    if not 1 <= args.jobs <= ctx.config.limits.max_jobs:
        raise ConfigError(
            "E-ARGS",
            "jobs outside the allowed range",
            field="--jobs",
            found=args.jobs,
            required=f"1..{ctx.config.limits.max_jobs}",
        )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    report = convert_batch(
        _batch_inputs(args.source),
        args.out_dir,
        ctx.config,
        jobs=args.jobs,
        report_path=report_path,
        force=args.force,
        backend=ctx.backend,
    )
    items = [{"path": i.path, "status": i.status, "refusal": i.refusal} for i in report.items]
    status = "ok" if report.exit_code == 0 else "partial"
    human = [f"{i.status:<10} {Path(i.path).name}" for i in report.items]
    human.append(f"report: {report_path}")
    payload = {
        "status": status,
        "items": items,
        "counts": report.counts,
        "report": str(report_path),
    }
    return Result(report.exit_code, payload, human)
