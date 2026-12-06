"""``pare dict build|inspect`` (contracts 002 cli.md §3)."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pare.cli.output import Result
from pare.corpus.registry import CorpusStore
from pare.dictionary.builder import build_dictionary
from pare.dictionary.format import load_dictionary
from pare.vocabulary import load_vocabulary

if TYPE_CHECKING:
    from pare.cli.main import Context


def register(sub: Any, name: str, help_text: str) -> None:
    parser = sub.add_parser(name, help=help_text)
    actions = parser.add_subparsers(dest="dict_action", metavar="<action>", required=True)
    build = actions.add_parser("build", help="build a dictionary from a frozen split")
    build.add_argument("--split", required=True, help="frozen split id")
    build.add_argument("--vocabulary", help="vocabulary id or TOML (default: config)")
    build.add_argument("--id", dest="dictionary_id", help="dictionary id (default: split id)")
    build.add_argument("--out", type=Path, help="output directory (default: <data>/dictionaries)")
    build.add_argument("--partial", action="store_true", help="allow words without templates")
    build.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    build.set_defaults(handler=run_build)
    inspect = actions.add_parser("inspect", help="show and verify a dictionary")
    inspect.add_argument("dictionary", type=Path)
    inspect.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    inspect.set_defaults(handler=run_inspect)


def run_build(ctx: Context) -> Result:
    args, cfg = ctx.args, ctx.config
    vocabulary = load_vocabulary(args.vocabulary or cfg.recognition.vocabulary)
    out_dir = args.out or Path(cfg.paths.data_root) / "dictionaries"
    build = build_dictionary(
        args.split,
        vocabulary,
        CorpusStore(cfg.paths.data_root),
        dictionary_id=args.dictionary_id or args.split,
        out_dir=out_dir,
        partial=args.partial,
        limits=cfg.recognition.limits,
    )
    payload = {**build.report, "path": build.path.as_posix(), "partial": build.header.partial}
    human = [
        f"dictionary {build.header.dictionary_id}: {build.header.n_templates} templates, "
        f"{build.header.n_words} words",
        f"content_sha256 {build.header.content_sha256}",
        f"written to {build.path}",
        *(f"  {w:<12} {n}" for w, n in build.report["templates_per_word"].items()),
    ]
    if build.report["missing_words"]:
        human.append("PARTIAL: missing " + ", ".join(build.report["missing_words"]))
    return Result(0, payload, human)


def run_inspect(ctx: Context) -> Result:
    loaded = load_dictionary(ctx.args.dictionary, limits=ctx.config.recognition.limits)
    header = loaded.header.model_dump(mode="json")
    counts = {key: loaded.counts_by(key) for key in ("word_id", "voice_id", "source_type")}
    human = [f"{k}: {v}" for k, v in header.items()]
    human.append("integrity: verified")
    for key, table in counts.items():
        human.append(f"templates per {key.removesuffix('_id')}:")
        human += [f"  {name:<40} {n}" for name, n in table.items()]
    return Result(0, {"header": header, "counts": counts, "integrity": "verified"}, human)
