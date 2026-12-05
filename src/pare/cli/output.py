"""CLI output helpers: one JSON object in --json mode, human text otherwise (cli.md §4)."""

from __future__ import annotations

import json
import logging
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, TextIO

import numpy as np

from pare.errors import PareError


@dataclass
class Result:
    """What a verb handler returns: an exit code, a JSON payload and optional human lines."""

    exit_code: int = 0
    payload: dict[str, Any] = field(default_factory=dict)
    human: list[str] = field(default_factory=list)


def _json_default(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if hasattr(value, "as_posix"):
        return value.as_posix()
    return str(value)


def emit(result: Result, *, as_json: bool, out: TextIO | None = None) -> None:
    stream = out or sys.stdout
    if as_json:
        payload = dict(result.payload)
        payload.setdefault("status", "ok" if result.exit_code == 0 else "failed")
        stream.write(json.dumps(payload, sort_keys=True, default=_json_default) + "\n")
        return
    for line in result.human:
        stream.write(line + "\n")


def emit_error(exc: BaseException, *, as_json: bool) -> None:
    if isinstance(exc, PareError):
        refusal = exc.to_dict()
        status = "refused" if exc.exit_code == 2 else "error"
    else:
        refusal = {"code": "E-INTERNAL", "message": f"{type(exc).__name__}: {exc}"}
        status = "error"
    if as_json:
        sys.stdout.write(json.dumps({"status": status, "refusal": refusal}, sort_keys=True) + "\n")
    else:
        detail = refusal.get("message", "")
        extra = [
            f"{key}={refusal[key]}"
            for key in ("field", "found", "required", "rule")
            if refusal.get(key) not in (None, "")
        ]
        sys.stderr.write(
            f"pare: {refusal['code']}: {detail}"
            + (f" ({', '.join(extra)})" if extra else "")
            + "\n"
        )


class RedactingFilter(logging.Filter):
    """Never let sample arrays reach the logs (NFR-006): arrays become a shape summary."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.args:
            args = record.args if isinstance(record.args, tuple) else (record.args,)
            record.args = tuple(_redact(a) for a in args)
        if isinstance(record.msg, np.ndarray):
            record.msg = _redact(record.msg)
        return True


def _redact(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return f"<array shape={value.shape} dtype={value.dtype}>"
    if isinstance(value, Mapping):
        return {k: _redact(v) for k, v in value.items()}
    return value


def configure_logging(level: str) -> None:
    root = logging.getLogger("pare")
    root.setLevel(level.upper())
    if not any(isinstance(h, logging.StreamHandler) for h in root.handlers):
        stream_handler = logging.StreamHandler(sys.stderr)
        stream_handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
        root.addHandler(stream_handler)
    for handler in root.handlers:
        if not any(isinstance(f, RedactingFilter) for f in handler.filters):
            handler.addFilter(RedactingFilter())
    if not any(isinstance(f, RedactingFilter) for f in root.filters):
        root.addFilter(RedactingFilter())
