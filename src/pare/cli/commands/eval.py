"""``pare eval run|compare`` (contracts 002 cli.md §6)."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pare.cli.output import Result
from pare.evaluation.representations import CONDITIONS, REPRESENTATIONS

if TYPE_CHECKING:
    from pare.cli.main import Context


def register(sub: Any, name: str, help_text: str) -> None:
    parser = sub.add_parser(name, help=help_text)
    actions = parser.add_subparsers(dest="eval_action", metavar="<action>", required=True)
    run = actions.add_parser("run", help="evaluate every trial of a role on a frozen split")
    run.add_argument("--split", required=True, help="frozen split id")
    run.add_argument("--dict", dest="dictionary", type=Path, required=True)
    run.add_argument("--rule", type=Path, help="rejection rule (omit: outcomes stay uncertain)")
    run.add_argument("--role", default="test", choices=("test", "validation"))
    run.add_argument("--representation", default="primary:pxr", choices=REPRESENTATIONS)
    run.add_argument(
        "--conditions", default="clean", help=f"comma-separated, from {', '.join(CONDITIONS)}"
    )
    run.add_argument("--vocabulary", help="vocabulary id or TOML (default: config)")
    run.add_argument("--matcher", help="matcher id (default: config)")
    run.add_argument("--out-dir", type=Path, help="default: <data_root>/eval")
    run.add_argument("--jobs", type=int, default=1, help="worker processes (default 1)")
    run.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    run.set_defaults(handler=run_eval)
    cmp = actions.add_parser("compare", help="side-by-side metrics of runs on identical trials")
    cmp.add_argument("runs", type=Path, nargs="+", metavar="RUN_DIR")
    cmp.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    cmp.set_defaults(handler=run_compare)


def _pct(value: float | None) -> str:
    return "-" if value is None else f"{100 * value:6.2f}%"


def run_eval(ctx: Context) -> Result:
    from pare.corpus.registry import CorpusStore
    from pare.dictionary.format import load_dictionary
    from pare.evaluation.recognition_eval import run_evaluation
    from pare.matching.registry import get_matcher
    from pare.recognition.rejection import freeze_rule, load_rule
    from pare.vocabulary import load_vocabulary

    args, cfg = ctx.args, ctx.config
    conditions = tuple(c.strip() for c in args.conditions.split(",") if c.strip())
    rule = None
    if args.rule is not None:
        # The rule is frozen on its first formal test evaluation (data-model §5).
        rule = freeze_rule(args.rule) if args.role == "test" else load_rule(args.rule)
    result = run_evaluation(
        args.split,
        CorpusStore(cfg.paths.data_root),
        load_vocabulary(args.vocabulary or cfg.recognition.vocabulary),
        load_dictionary(args.dictionary, limits=cfg.recognition.limits),
        matcher=get_matcher(args.matcher or cfg.recognition.matcher),
        cfg=cfg,
        rule=rule,
        out_dir=args.out_dir or Path(cfg.paths.data_root) / "eval",
        role=args.role,
        representation=args.representation,
        conditions=conditions,
        jobs=args.jobs,
    )
    human = [
        f"run {result.run_id}: {result.run['n_trials']} trials x {len(conditions)} condition(s)"
    ]
    human.append(
        f"{'condition':<10} {'source':<20} {'top1':>8} {'top3':>8} {'FR':>8} {'unk.rej':>8}"
    )
    for cond, sources in result.metrics["by_condition"].items():
        for src, group in sources.items():
            m = group["metrics"]
            human.append(
                f"{cond:<10} {src:<20} {_pct(m['top1']['value']):>8} {_pct(m['top3']['value']):>8}"
                f" {_pct(m['invocab_false_rejection']['value']):>8}"
                f" {_pct(m['unknown_rejection']['value']):>8}"
            )
    human.append(f"written {result.directory}")
    payload = {
        "status": "ok",
        "run_id": result.run_id,
        "directory": result.directory.as_posix(),
        "run": result.run,
        "metrics": result.metrics,
    }
    return Result(0, payload, human)


def run_compare(ctx: Context) -> Result:
    from pare.evaluation.recognition_eval import compare_runs

    table = compare_runs(ctx.args.runs)
    reps = table["representations"]
    human = [f"trial set {table['trial_set_sha256']} ({table['role']}); runs: {', '.join(reps)}"]
    human.append(
        f"{'condition':<10} {'source':<20} {'metric':<24} "
        + " ".join(f"{r[-22:]:>22}" for r in reps)
    )
    for row in table["rows"]:
        cells = []
        pairs = zip(row["values"], row["difference_from_first"], strict=True)
        for i, (value, diff) in enumerate(pairs):
            text = _pct(value)
            if i > 0 and diff is not None:
                text += f" ({100 * diff:+.2f})"
            cells.append(f"{text:>22}")
        human.append(
            f"{row['condition']:<10} {row['source']:<20} {row['metric']:<24} " + " ".join(cells)
        )
    return Result(0, {"status": "ok", **table}, human)
