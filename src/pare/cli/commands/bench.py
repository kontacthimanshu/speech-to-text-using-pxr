"""``pare bench phase1|recognise`` - latency p50/p95, RTF, peak RSS and sizes (SC-074, SC-206)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pare.bench.runner import (
    DEFAULT_REPEAT,
    Comparison,
    compare_to_baseline,
    default_inputs,
    load_baseline,
    render_bench_md,
    run_bench,
)
from pare.cli.output import Result
from pare.provenance.store import write_bytes_atomic

if TYPE_CHECKING:
    from pare.cli.main import Context


def register(sub: Any, name: str, help_text: str) -> None:
    bench = sub.add_parser(name, help=help_text)
    actions = bench.add_subparsers(dest="bench_action", metavar="<action>", required=True)
    p = actions.add_parser("phase1", help="repeated conversions over fixture WAVs")
    p.add_argument("--inputs", type=Path, nargs="+", default=None)
    p.add_argument("--repeat", type=int, default=DEFAULT_REPEAT)
    p.add_argument("--out-dir", type=Path, default=Path("artifacts/bench"))
    p.add_argument(
        "--baseline",
        type=Path,
        default=None,
        help="accepted baseline TOML (default benchmarks/reference-machine.toml)",
    )
    p.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    p.set_defaults(handler=phase1)
    r = actions.add_parser("recognise", help="WAV-to-result recognition latency (SC-206)")
    r.add_argument(
        "--dict",
        dest="dictionary",
        type=Path,
        default=None,
        help="dictionary (default: the fixture dictionary, built into --out-dir)",
    )
    r.add_argument("--inputs", type=Path, nargs="+", default=None)
    r.add_argument("--rule", type=Path, default=None)
    r.add_argument("--repeat", type=int, default=DEFAULT_REPEAT)
    r.add_argument("--out-dir", type=Path, default=Path("artifacts/bench"))
    r.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    r.set_defaults(handler=recognise_bench)


def phase1(ctx: Context) -> Result:
    a = ctx.args
    root = ctx.repo_root
    inputs = a.inputs or default_inputs(root)
    result = run_bench(list(inputs), a.out_dir, repeat=a.repeat, cfg=ctx.config)
    baseline, approvals = load_baseline(
        a.baseline or root / "benchmarks" / "reference-machine.toml"
    )
    if a.inputs is None and a.repeat == DEFAULT_REPEAT:
        comparison = compare_to_baseline(result.summary, baseline, approvals=approvals)
    else:
        comparison = Comparison(
            None,
            reason=(
                "custom workload (--inputs or --repeat differ from the baseline workload): "
                "not comparable with the accepted baseline"
            ),
        )
    data = {**result.to_dict(), "regression": comparison.to_dict()}
    write_bytes_atomic(
        a.out_dir / "bench-phase1.json",
        (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8"),
        force=True,
    )
    write_bytes_atomic(
        a.out_dir / "bench-phase1.md",
        render_bench_md(result, comparison).encode("utf-8"),
        force=True,
    )
    code = 1 if comparison.passed is False else 0
    s = result.summary
    human = [
        f"{result.runs} runs: latency p50 {s['latency_ms_p50']} ms, p95 "
        f"{s['latency_ms_p95']} ms, RTF p95 {s['rtf_p95']}, peak RSS {s['peak_rss_bytes']}",
        f"regression: {comparison.reason or comparison.ratios}",
    ]
    return Result(
        code,
        {
            "status": "ok" if code == 0 else "failed",
            "summary": s,
            "runs": result.runs,
            "regression": comparison.to_dict(),
            "out_dir": str(a.out_dir),
        },
        human,
    )


def recognise_bench(ctx: Context) -> Result:
    from pare.bench.runner import fixture_dictionary, recognise_inputs, run_bench_recognise

    a = ctx.args
    root = ctx.repo_root
    dictionary = a.dictionary or fixture_dictionary(root, a.out_dir / "dict")
    data = run_bench_recognise(
        list(a.inputs or recognise_inputs(root)),
        dictionary,
        repeat=a.repeat,
        cfg=ctx.config,
        rule=a.rule,
    )
    write_bytes_atomic(
        a.out_dir / "bench-recognise.json",
        (json.dumps(data, indent=2, sort_keys=True) + chr(10)).encode("utf-8"),
        force=True,
    )
    s = data["summary"]
    w = data["workload"]
    human = [
        f"{data['runs']} recognitions ({len(w['inputs'])} inputs x {w['repeat']}, "
        f"{w['n_templates']} templates): p50 {s['latency_ms_p50']} ms, "
        f"p95 {s['latency_ms_p95']} ms, peak RSS {s['peak_rss_bytes']}",
    ]
    return Result(0, {"status": "ok", **data, "out_dir": str(a.out_dir)}, human)
