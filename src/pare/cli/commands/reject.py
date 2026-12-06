"""``pare reject fit|show`` (contracts 002 cli.md §5)."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pare.cli.output import Result
from pare.corpus.registry import CorpusStore
from pare.dictionary.format import load_dictionary
from pare.matching.registry import get_matcher
from pare.recognition.fitting import fit_on_split
from pare.recognition.rejection import load_rule, save_rule, tradeoff
from pare.vocabulary import load_vocabulary

if TYPE_CHECKING:
    from pare.cli.main import Context

from pare.evaluation.representations import REPRESENTATIONS


def register(sub: Any, name: str, help_text: str) -> None:
    parser = sub.add_parser(name, help=help_text)
    actions = parser.add_subparsers(dest="reject_action", metavar="<action>", required=True)
    fit = actions.add_parser("fit", help="fit the rejection rule on the validation role")
    fit.add_argument("--split", required=True, help="frozen split id")
    fit.add_argument("--dict", dest="dictionary", type=Path, required=True)
    fit.add_argument("--vocabulary", help="vocabulary id or TOML (default: config)")
    fit.add_argument("--matcher", help="matcher id (default: config)")
    fit.add_argument("--representation", default="primary:pxr", choices=REPRESENTATIONS)
    fit.add_argument("--out", type=Path, help="rule file (default: <data>/rules/...)")
    fit.add_argument("--jobs", type=int, default=1, help="worker processes (default 1)")
    fit.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    fit.set_defaults(handler=run_fit)
    show = actions.add_parser("show", help="show a rejection rule")
    show.add_argument("rule", type=Path)
    show.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    show.set_defaults(handler=run_show)


def write_tradeoff(rows: list[dict[str, float]], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            ["threshold", "unknown_rejection", "invocab_false_rejection"],
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({k: f"{v:.6g}" for k, v in row.items()})
    return path


def run_fit(ctx: Context) -> Result:
    args, cfg = ctx.args, ctx.config
    matcher = get_matcher(args.matcher or cfg.recognition.matcher)
    dictionary = load_dictionary(args.dictionary, limits=cfg.recognition.limits)
    vocabulary = load_vocabulary(args.vocabulary or cfg.recognition.vocabulary)
    rule, scores = fit_on_split(
        args.split,
        CorpusStore(cfg.paths.data_root),
        vocabulary,
        dictionary,
        matcher=matcher,
        cfg=cfg,
        representation=args.representation,
        jobs=args.jobs,
    )
    out = args.out or (
        Path(cfg.paths.data_root)
        / "rules"
        / f"{args.split}.{matcher.matcher_id}.{args.representation.replace(':', '-')}.json"
    )
    save_rule(rule, out)
    curve = write_tradeoff(
        tradeoff(scores, tau_margin=rule.tau_margin), out.with_name(out.stem + ".tradeoff.csv")
    )
    payload = {
        "rule": out.as_posix(),
        "tradeoff": curve.as_posix(),
        "tau_distance": rule.tau_distance,
        "tau_margin": rule.tau_margin,
        "fit_report": rule.fit_report,
        "content_sha256": rule.content_sha256,
    }
    report = rule.fit_report
    human = [
        f"rule {rule.rule_id} ({rule.representation}) fitted on {args.split} "
        "(validation, enrolled voices)",
        f"tau_distance {rule.tau_distance:.4f}   tau_margin {rule.tau_margin:.4f}",
        f"in-vocabulary not recognised {report['invocab_nonrecognised_rate']:.3f} "
        f"(target <= 0.03, met: {report['target_met']})",
        f"written {out} and {curve}",
    ]
    return Result(0, payload, human)


def run_show(ctx: Context) -> Result:
    rule = load_rule(ctx.args.rule)
    doc = rule.model_dump(mode="json")
    human = [f"state: {rule.state}"]
    human += [f"{k}: {v}" for k, v in doc.items() if k not in ("state", "fit_report")]
    human += [f"fit_report.{k}: {v}" for k, v in rule.fit_report.items()]
    return Result(0, {"rule": doc}, human)
