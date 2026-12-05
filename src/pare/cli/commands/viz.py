"""``pare viz <wav|pxr> --out FILE.png [--kind waveform|logmel|pxr|all]`` (extra ``viz``)."""

from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pare.cli.output import Result
from pare.errors import ConfigError

if TYPE_CHECKING:
    from pare.cli.main import Context


def register(sub: Any, name: str, help_text: str) -> None:
    viz = sub.add_parser(name, help=help_text)
    viz.add_argument("source", type=Path, help="a .wav or .pxr file")
    viz.add_argument("--out", type=Path, required=True, help="PNG destination")
    viz.add_argument(
        "--kind",
        choices=["waveform", "logmel", "pxr", "all"],
        default="all",
        help="panels to draw: waveform, logmel, pxr or all",
    )
    viz.add_argument("--pxr", type=Path, default=None, help="PXR to show beside a WAV source")
    viz.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    viz.set_defaults(handler=run_viz)


def run_viz(ctx: Context) -> Result:
    if importlib.util.find_spec("matplotlib") is None:
        raise ConfigError(
            "E-CONFIG-INVALID",
            "pare viz needs the optional extra 'viz'",
            found="matplotlib missing",
            required="uv sync --extra viz",
        )
    from pare.viz.render import render

    args = ctx.args
    info = render(args.source, args.out, kind=args.kind, pxr=args.pxr, limits=ctx.config.limits)
    payload = {"status": "ok", "out": str(args.out), "panels": info.panels, "labels": info.labels}
    return Result(0, payload, [f"wrote {args.out} ({', '.join(info.panels)})"])
