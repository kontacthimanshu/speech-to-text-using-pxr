"""``pare env fingerprint [--out FILE]``."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pare.cli.output import Result
from pare.provenance.canonical_json import canonical_json
from pare.provenance.env import environment_fingerprint
from pare.provenance.store import write_bytes_atomic

if TYPE_CHECKING:
    from pare.cli.main import Context


def register(sub: Any, name: str, help_text: str) -> None:
    env = sub.add_parser(name, help=help_text)
    actions = env.add_subparsers(dest="env_action", metavar="<action>", required=True)
    fp = actions.add_parser("fingerprint", help="write an EnvironmentFingerprint")
    fp.add_argument("--out", type=Path, help="also write the fingerprint as canonical JSON")
    fp.add_argument("--force", action="store_true", help="overwrite --out")
    fp.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    fp.set_defaults(handler=fingerprint)


def fingerprint(ctx: Context) -> Result:
    fp = environment_fingerprint(ctx.repo_root)
    data = fp.model_dump(mode="json")
    out: Path | None = ctx.args.out
    if out is not None:
        write_bytes_atomic(out, canonical_json(data), force=ctx.args.force)
    human = [f"env_id {fp.env_id}", f"{fp.os} {fp.os_release} | {fp.cpu_model}"]
    human.append(f"python {fp.python_version} numpy {fp.numpy_version} scipy {fp.scipy_version}")
    if out is not None:
        human.append(f"written: {out.name}")
    return Result(0, {"status": "ok", "fingerprint": data, "out": out.name if out else None}, human)
