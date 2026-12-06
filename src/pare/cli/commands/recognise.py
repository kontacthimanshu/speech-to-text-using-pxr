"""``pare recognise`` and ``pare recognise-batch`` (contracts 002 cli.md §4)."""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pare.cli.output import Result
from pare.config.schemas import ProjectConfig
from pare.dictionary.format import LoadedDictionary, load_dictionary
from pare.errors import ConfigError, PareError
from pare.matching.registry import get_matcher
from pare.recognition.rejection import RejectionRule, load_rule
from pare.recognition.result import RecognitionResult
from pare.recognition.service import recognise

if TYPE_CHECKING:
    from pare.cli.main import Context


def _common(parser: Any) -> None:
    parser.add_argument("--dict", dest="dictionary", type=Path, help="dictionary (.pxrdict)")
    parser.add_argument("--rule", type=Path, help="frozen rejection rule (default: config)")
    parser.add_argument("--matcher", help="matcher id (default: config)")
    parser.add_argument("--top", type=int, default=3, help="candidates to show (default 3)")
    parser.add_argument("--json", action="store_true", default=argparse.SUPPRESS)


def register(sub: Any, name: str, help_text: str) -> None:
    parser = sub.add_parser(name, help=help_text)
    if name == "recognise":
        parser.add_argument("input", type=Path, help="a .wav, .m4a or .pxr file")
        parser.add_argument("--sidecar", type=Path, help="sidecar of a .pxr input")
        parser.add_argument("--keep-pxr", type=Path, help="keep the converted PXR of a WAV here")
        parser.add_argument("--alignment-png", type=Path, help="write the rank-1 alignment figure")
        _common(parser)
        parser.set_defaults(handler=run_recognise)
    else:
        parser.add_argument("inputs", type=Path, help="a directory or a list.jsonl of inputs")
        parser.add_argument("--out", type=Path, help="write results.jsonl here")
        parser.add_argument("--jobs", type=int, default=1, help="parallel workers")
        _common(parser)
        parser.set_defaults(handler=run_batch)


def _dictionary(ctx: Context) -> LoadedDictionary:
    path = ctx.args.dictionary or ctx.config.recognition.dictionary
    if path is None:
        raise ConfigError(
            "E-ARGS",
            "no dictionary given",
            field="--dict",
            required="--dict or config recognition.dictionary",
        )
    return load_dictionary(path, limits=ctx.config.recognition.limits)


def _rule(ctx: Context) -> RejectionRule | None:
    path = ctx.args.rule or ctx.config.recognition.rejection_rule
    return None if path is None else load_rule(path)


def _options(ctx: Context) -> dict[str, Any]:
    cfg: ProjectConfig = ctx.config
    return {
        "matcher": get_matcher(ctx.args.matcher or cfg.recognition.matcher),
        "rule": _rule(ctx),
        "top": ctx.args.top,
        "cfg": cfg,
    }


def human_lines(result: RecognitionResult) -> list[str]:
    cands = result.candidates
    if result.outcome == "recognised" and cands:
        tail = ""
        if result.margin is not None and len(cands) > 1:
            tail = f', margin {100 * result.margin:.1f}% over "{cands[1].word}"'
        head = f'recognised: "{cands[0].word}"   (distance {cands[0].distance_norm:.3f}{tail})'
    elif result.outcome == "uncertain" and result.reason is None and cands:
        head = (
            f'uncertain (no rejection rule): best "{cands[0].word}" '
            f"(distance {cands[0].distance_norm:.3f})"
        )
    elif result.outcome == "uncertain" and cands:
        head = f'uncertain: {result.reason}; best "{cands[0].word}"'
    else:
        head = f"rejected: {result.reason}"
    lines = [head]
    if cands:
        lines.append(f"{'rank':<6}{'word':<12}{'distance':<10}best template")
        lines += [
            f"{c.rank:<6}{c.word:<12}{c.distance_norm:<10.3f}{c.best_template_id}" for c in cands
        ]
    if result.quality_flags:
        lines.append("flags: " + ", ".join(result.quality_flags))
    return lines


def _alignment_png(
    ctx: Context, result: RecognitionResult, dictionary: LoadedDictionary, options: dict[str, Any]
) -> None:
    if result.alignment is None or not result.candidates:
        return
    from pare.matching.base import prepare_dictionary
    from pare.matching.frontend import prepare
    from pare.recognition.service import load_input
    from pare.viz.alignment import render_alignment

    item = load_input(ctx.args.input, options["cfg"], sidecar=ctx.args.sidecar)
    query = prepare(item.matrix)
    best = result.candidates[0]
    template = prepare_dictionary(dictionary).utterance(best.best_template_id)
    render_alignment(
        query.features,
        template.features,
        result.alignment.pairs,
        ctx.args.alignment_png,
        title=f"{best.word}: {best.best_template_id}",
    )


def run_recognise(ctx: Context) -> Result:
    dictionary = _dictionary(ctx)
    options = _options(ctx)
    result = recognise(
        ctx.args.input,
        dictionary,
        sidecar=ctx.args.sidecar,
        keep_pxr=ctx.args.keep_pxr,
        **options,
    )
    if ctx.args.alignment_png is not None:
        _alignment_png(ctx, result, dictionary, options)
    return Result(0, result.model_dump(mode="json"), human_lines(result))


def _batch_inputs(source: Path) -> list[Path]:
    if source.is_dir():
        return sorted(p for p in source.iterdir() if p.suffix.lower() in (".wav", ".m4a", ".pxr"))
    rows = []
    for line in source.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            path = Path(entry["path"] if isinstance(entry, dict) else entry)
            rows.append(path if path.is_absolute() else source.parent / path)
    return rows


def run_batch(ctx: Context) -> Result:
    dictionary = _dictionary(ctx)
    options = _options(ctx)
    inputs = _batch_inputs(ctx.args.inputs)

    def one(path: Path) -> dict[str, Any]:
        try:
            return recognise(path, dictionary, **options).model_dump(mode="json")
        except PareError as exc:
            return {"input": path.as_posix(), "status": "refused", "refusal": exc.to_dict()}

    if ctx.args.jobs > 1:
        with ThreadPoolExecutor(max_workers=ctx.args.jobs) as pool:
            rows = list(pool.map(one, inputs))
    else:
        rows = [one(p) for p in inputs]
    refused = sum(1 for r in rows if r.get("status") == "refused")
    lines = [json.dumps(r, sort_keys=True, separators=(",", ":")) for r in rows]
    payload: dict[str, Any] = {"n_inputs": len(rows), "n_refused": refused}
    if ctx.args.out is not None:
        ctx.args.out.parent.mkdir(parents=True, exist_ok=True)
        ctx.args.out.write_text("".join(x + "\n" for x in lines), encoding="utf-8", newline="\n")
        payload["out"] = ctx.args.out.as_posix()
        human = [f"{len(rows)} inputs, {refused} refused; results in {ctx.args.out}"]
    else:
        payload["results"] = rows
        human = lines
    if refused:
        payload["status"] = "refused"
    return Result(2 if refused else 0, payload, human)
