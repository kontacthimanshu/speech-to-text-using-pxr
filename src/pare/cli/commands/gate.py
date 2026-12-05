"""``pare gate run --phase 1`` - exit 0 PASS, 10 FAIL, 11 BLOCKED (contracts/cli.md)."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pare.cli.output import Result
from pare.evaluation.gate import exit_code, run_gate

if TYPE_CHECKING:
    from pare.cli.main import Context


def register(sub: Any, name: str, help_text: str) -> None:
    gate = sub.add_parser(name, help=help_text)
    actions = gate.add_subparsers(dest="gate_action", metavar="<action>", required=True)
    r = actions.add_parser("run", help="collect evidence, evaluate the gate, write reports")
    r.add_argument("--phase", type=int, required=True)
    r.add_argument(
        "--gate-config",
        type=Path,
        default=None,
        help="gate definition (default configs/gates/phase<N>.toml)",
    )
    r.add_argument("--out-dir", type=Path, default=Path("artifacts/gate"))
    r.add_argument(
        "--evidence",
        type=Path,
        default=None,
        help="use precomputed collector outputs instead of collecting",
    )
    r.add_argument(
        "--with-tests",
        action="store_true",
        help="run pytest + coverage first (clean-environment gate)",
    )
    r.add_argument("--test-marker", default="not network")
    r.add_argument("--junit", type=Path, default=None, help="existing JUnit XML to use")
    r.add_argument("--coverage-json", type=Path, default=None, help="existing coverage JSON to use")
    r.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    r.set_defaults(handler=run)


def run(ctx: Context) -> Result:
    a = ctx.args
    report = run_gate(
        a.phase,
        gate_config=a.gate_config,
        out_dir=a.out_dir,
        repo_root=ctx.repo_root if a.gate_config is None else None,
        cfg=ctx.config,
        evidence_dir=a.evidence,
        with_tests=a.with_tests,
        test_marker=a.test_marker,
        junit=a.junit,
        coverage=a.coverage_json,
    )
    code = exit_code(report)
    counts: dict[str, int] = {}
    for c in report.criteria:
        counts[c.status] = counts.get(c.status, 0) + 1
    payload = {
        "status": "ok" if code == 0 else "failed",
        "gate_status": report.status,
        "awaiting_owner": report.awaiting_owner,
        "gate_sha256": report.gate_sha256,
        "criteria": counts,
        "report_json": str(a.out_dir / "gate-report.json"),
        "report_md": str(a.out_dir / "gate-report.md"),
    }
    human = [
        f"gate {report.gate_id} phase {report.phase}: {report.status}"
        + (
            f" (awaiting owner: {', '.join(report.awaiting_owner)})"
            if report.awaiting_owner
            else ""
        )
    ]
    human += [f"  {c.id:8} {c.status:13} {c.reason or ''}" for c in report.criteria]
    human.append(f"reports: {payload['report_json']}, {payload['report_md']}")
    return Result(code, payload, human)
