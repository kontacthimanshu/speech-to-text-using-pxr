"""``pare pxr decode`` and ``pare pxr inspect`` - PXR + sidecar only, never audio."""

from __future__ import annotations

import argparse
import io
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from pare.cli.output import Result
from pare.guards.file_audit import record_opens
from pare.provenance.store import write_bytes_atomic
from pare.pxr.acoustic import (
    TimingUnknownMatrix,
    native_conformance,
    read_acoustic_pxr,
    sidecar_path_for,
)
from pare.pxr.port import PxrLimits
from pare.quantize import from_gray

if TYPE_CHECKING:
    from pare.cli.main import Context


def register(sub: Any, name: str, help_text: str) -> None:
    pxr = sub.add_parser(name, help=help_text)
    actions = pxr.add_subparsers(dest="pxr_action", metavar="<action>", required=True)
    decode = actions.add_parser("decode", help="decode and validate a PXR (+ sidecar)")
    decode.add_argument("file", type=Path)
    decode.add_argument("--sidecar", type=Path, default=None)
    decode.add_argument("--out-npz", type=Path, default=None)
    decode.add_argument("--force", action="store_true")
    decode.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    decode.set_defaults(handler=run_decode)
    inspect = actions.add_parser("inspect", help="dimensions, timing, stats, histogram")
    inspect.add_argument("file", type=Path)
    inspect.add_argument("--sidecar", type=Path, default=None)
    inspect.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    inspect.set_defaults(handler=run_inspect)


def _limits(ctx: Context) -> PxrLimits:
    return PxrLimits(ctx.config.limits.pxr_max_dimension, ctx.config.limits.pxr_max_bytes)


def _sidecar_arg(file: Path, given: Path | None) -> Path | None:
    if given is not None:
        return given
    default = sidecar_path_for(file)
    return default if default.is_file() else None


def run_decode(ctx: Context) -> Result:
    args = ctx.args
    sidecar = _sidecar_arg(args.file, args.sidecar)
    limits = _limits(ctx)
    with record_opens() as opened:
        result = read_acoustic_pxr(args.file, sidecar, limits)
    files_opened = sorted(dict.fromkeys(opened))
    payload: dict[str, Any] = {
        "status": "ok",
        "file": str(args.file),
        "width": int(result.gray.shape[1]),
        "height": int(result.gray.shape[0]),
        "pxr_sha256": result.pxr_sha256,
        "timing_unknown": isinstance(result, TimingUnknownMatrix),
        "files_opened": files_opened,
    }
    if not isinstance(result, TimingUnknownMatrix):
        payload["original_duration_s"] = str(result.sidecar.timing.original_duration_s)
        payload["feature_config_id"] = result.sidecar.feature_config["config_id"]
        payload["n_frames"] = int(result.timing.n_frames)
        payload["codec_backend"] = result.sidecar.pxr.codec_backend
        payload["reference_conformance"] = result.sidecar.pxr.reference_conformance
    if args.out_npz is not None:
        arrays: dict[str, Any] = {"gray": result.gray}
        if not isinstance(result, TimingUnknownMatrix):
            arrays["db"] = from_gray(result.gray, result.sidecar.mapping)
            arrays["frame_start_s"] = result.timing.frame_starts()
        buffer = io.BytesIO()
        np.savez(buffer, **arrays)
        write_bytes_atomic(args.out_npz, buffer.getvalue(), force=args.force)
        payload["out_npz"] = str(args.out_npz)
    human = [f"{args.file.name}: {payload['width']} frames x {payload['height']} bands, valid"]
    if payload["timing_unknown"]:
        human.append("no sidecar: timing_unknown (not eligible as recognition input)")
    return Result(0, payload, human)


def run_inspect(ctx: Context) -> Result:
    args = ctx.args
    sidecar = _sidecar_arg(args.file, args.sidecar)
    result = read_acoustic_pxr(args.file, sidecar, _limits(ctx))
    histogram = np.bincount(result.gray.reshape(-1), minlength=256).tolist()
    payload: dict[str, Any] = {
        "status": "ok",
        "file": str(args.file),
        "bytes": args.file.stat().st_size,
        "width": int(result.gray.shape[1]),
        "height": int(result.gray.shape[0]),
        "pxr_sha256": result.pxr_sha256,
        "histogram": histogram,
        "distinct_values": int(np.count_nonzero(histogram)),
        "timing_unknown": isinstance(result, TimingUnknownMatrix),
        "reference_conformance": native_conformance(),
    }
    if not isinstance(result, TimingUnknownMatrix):
        sc = result.sidecar
        payload["reference_conformance"] = sc.pxr.reference_conformance
        payload["codec_backend"] = sc.pxr.codec_backend
        payload["codec_version"] = sc.pxr.codec_version
        payload["timing"] = sc.timing.model_dump(mode="json")
        payload["quantization"] = sc.quantization.model_dump(mode="json")
        payload["feature_config_id"] = sc.feature_config["config_id"]
    human = [
        f"{args.file.name}: {payload['width']}x{payload['height']}, {payload['bytes']} bytes, "
        f"{payload['distinct_values']} distinct values",
        f"conformance: {payload['reference_conformance']}",
    ]
    if "timing" in payload:
        human.append(
            f"duration {payload['timing']['original_duration_s']} s, "
            f"{payload['timing']['n_frames']} frames"
        )
    return Result(0, payload, human)
