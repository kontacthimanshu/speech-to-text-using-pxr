"""``pare`` research CLI root (contracts/cli.md).

Each verb is a thin adapter over a library function. Verb modules live in
``pare.cli.commands`` and expose ``register(subparsers, name)``; the root owns global options,
exit-code mapping and output.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path
from typing import NoReturn

from pare.cli.output import Result, configure_logging, emit, emit_error
from pare.config.loader import load_config
from pare.config.schemas import ProjectConfig
from pare.errors import ConfigError, exit_code_for


class ExitCode(IntEnum):
    """Process exit codes (contracts/cli.md §3); 1/2/4/5 mirror cssimg's meanings."""

    SUCCESS = 0
    NOT_LOSSLESS = 1
    UNSUPPORTED_INPUT = 2
    INVALID_ARGUMENTS = 4
    INTERNAL_ERROR = 5
    BUDGET_OR_CANCELLED = 6
    NETWORK_DISABLED = 7
    GATE_FAIL = 10
    GATE_BLOCKED = 11


#: verb name -> (command module, one-line help)
VERBS: list[tuple[str, str, str]] = [
    ("audio", "audio", "validate WAV files without decoding beyond what validation needs"),
    ("convert", "convert", "convert one WAV to PXR + sidecar (+ float features)"),
    ("convert-batch", "convert", "convert many WAVs deterministically"),
    ("pxr", "pxr", "decode or inspect acoustic PXR documents"),
    ("viz", "viz", "render waveform / log-Mel / PXR images (extra 'viz')"),
    ("corpus", "corpus", "plan, generate, import, curate, split, freeze and audit corpora"),
    ("env", "env", "environment fingerprint"),
    ("bench", "bench", "Phase 1 performance benchmark"),
    ("gate", "gate", "run a phase acceptance gate"),
    ("vocab", "vocab", "show or validate a recognition vocabulary"),
    ("dict", "dict", "build or inspect an acoustic template dictionary (.pxrdict)"),
    ("recognise", "recognise", "recognise one WAV or PXR file into a ranked word result"),
    ("recognise-batch", "recognise", "recognise many inputs deterministically"),
    ("reject", "reject", "fit or show a rejection rule (validation role only)"),
    ("eval", "eval", "run or compare recognition evaluations on a frozen split"),
]


class ArgsError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ArgsError(message)


@dataclass
class Context:
    """Everything a verb handler needs besides its own arguments."""

    args: argparse.Namespace
    as_json: bool
    allow_network: bool
    _config: ProjectConfig | None = field(default=None, repr=False)

    @property
    def config(self) -> ProjectConfig:
        if self._config is None:
            path = getattr(self.args, "config", None)
            self._config = load_config(Path(path) if path else None)
        return self._config

    @property
    def backend(self) -> str:
        chosen = getattr(self.args, "pxr_backend", None)
        return str(chosen) if chosen else self.config.pxr.backend

    @property
    def repo_root(self) -> Path:
        return self.config.base_dir or Path.cwd()


Handler = Callable[[Context], Result]


def _unavailable(name: str) -> Handler:
    def handler(_ctx: Context) -> Result:
        raise ConfigError("E-ARGS", f"verb '{name}' is not available in this build")

    return handler


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="pare",
        description="PXR Acoustic Recognition Engine (PARE) research CLI. Offline by default.",
    )
    parser.add_argument("--config", help="project config TOML (default: ./pare.toml if present)")
    parser.add_argument("--json", action="store_true", help="emit exactly one JSON object")
    net = parser.add_mutually_exclusive_group()
    net.add_argument("--offline", dest="allow_network", action="store_false", default=False)
    net.add_argument("--allow-network", dest="allow_network", action="store_true")
    parser.add_argument("--pxr-backend", choices=["native", "reference"], default=None)
    parser.add_argument(
        "--log-level", default="warning", choices=["debug", "info", "warning", "error"]
    )
    sub = parser.add_subparsers(dest="verb", metavar="<verb>", parser_class=_Parser)
    for name, module, help_text in VERBS:
        try:
            commands = importlib.import_module(f"pare.cli.commands.{module}")
        except ModuleNotFoundError as exc:
            if exc.name != f"pare.cli.commands.{module}":
                raise
            p = sub.add_parser(name, help=f"{help_text} (not available in this build)")
            p.set_defaults(handler=_unavailable(name))
            continue
        commands.register(sub, name, help_text)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    as_json = "--json" in argv
    try:
        parser = build_parser()
        args = parser.parse_args(argv)
    except ArgsError as exc:
        emit_error(ConfigError("E-ARGS", str(exc)), as_json=as_json)
        return int(ExitCode.INVALID_ARGUMENTS)
    except SystemExit as exc:  # --help / --version
        return int(exc.code or 0)
    if not getattr(args, "verb", None) or not hasattr(args, "handler"):
        parser.print_help(sys.stderr)
        return int(ExitCode.INVALID_ARGUMENTS)
    configure_logging(args.log_level)
    ctx = Context(args=args, as_json=args.json, allow_network=args.allow_network)
    try:
        result: Result = args.handler(ctx)
    except KeyboardInterrupt:
        from pare.errors import Cancelled

        exc2 = Cancelled("E-CANCELLED", "interrupted")
        emit_error(exc2, as_json=as_json)
        return int(ExitCode.BUDGET_OR_CANCELLED)
    except FileNotFoundError as exc:
        missing = ConfigError(
            "E-ARGS",
            "input file not found",
            field="path",
            found=Path(exc.filename).name if exc.filename else None,
            required="an existing file",
        )
        emit_error(missing, as_json=args.json)
        return int(ExitCode.INVALID_ARGUMENTS)
    except Exception as exc:
        emit_error(exc, as_json=args.json)
        return exit_code_for(exc)
    emit(result, as_json=args.json)
    return int(result.exit_code)


if __name__ == "__main__":
    sys.exit(main())
