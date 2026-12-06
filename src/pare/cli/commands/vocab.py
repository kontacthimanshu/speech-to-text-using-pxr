"""``pare vocab show|validate`` (contracts 002 cli.md §1).

Loading a vocabulary validates it (homophones, OOV disjointness, lexicon resolution, confusable
references), so ``validate`` is a load that reports success; refusals carry ``E-VOCAB-*`` (exit 2)
and an unknown file is a configuration error (exit 4)."""

from __future__ import annotations

import argparse
from typing import TYPE_CHECKING, Any

from pare.cli.output import Result
from pare.vocabulary import load_vocabulary
from pare.vocabulary.model import Vocabulary

if TYPE_CHECKING:
    from pare.cli.main import Context


def register(sub: Any, name: str, help_text: str) -> None:
    parser = sub.add_parser(name, help=help_text)
    actions = parser.add_subparsers(dest="vocab_action", metavar="<action>", required=True)
    show = actions.add_parser("show", help="words, pronunciations, confusables, human coverage")
    show.add_argument("vocabulary", nargs="?", help="vocabulary id or TOML (default: config)")
    show.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    show.set_defaults(handler=run_show)
    validate = actions.add_parser("validate", help="validate a vocabulary TOML")
    validate.add_argument("file", help="vocabulary TOML (or a packaged id)")
    validate.add_argument("--json", action="store_true", default=argparse.SUPPRESS)
    validate.set_defaults(handler=run_validate)


def summary(vocab: Vocabulary) -> list[str]:
    covered = [w for w in vocab.words if w.human_sources]
    return [
        f"{vocab.vocabulary_id} {vocab.version} ({vocab.lexicon}): {len(vocab.words)} words, "
        f"{len(covered)} with licensed human recordings, {len(vocab.oov_words)} OOV words",
        f"content {vocab.content_sha256}",
    ]


def run_show(ctx: Context) -> Result:
    vocab = load_vocabulary(ctx.args.vocabulary or ctx.config.recognition.vocabulary)
    human = summary(vocab)
    human.append(f"{'word':<10}{'pronunciations':<28}{'confusable with':<24}human sources")
    for w in vocab.words:
        prons = " | ".join(" ".join(p) for p in w.pronunciations)
        human.append(
            f"{w.word_id:<10}{prons:<28}{', '.join(w.confusable_with) or '-':<24}"
            f"{', '.join(w.human_sources) or 'none (blocked until a licensed source)'}"
        )
    human.append("OOV: " + ", ".join(vocab.oov_words))
    return Result(0, {"vocabulary": vocab.model_dump(mode="json")}, human)


def run_validate(ctx: Context) -> Result:
    vocab = load_vocabulary(ctx.args.file)
    payload = {
        "valid": True,
        "vocabulary_id": vocab.vocabulary_id,
        "words": len(vocab.words),
        "oov_words": len(vocab.oov_words),
        "content_sha256": vocab.content_sha256,
    }
    return Result(0, payload, ["valid: " + summary(vocab)[0]])
