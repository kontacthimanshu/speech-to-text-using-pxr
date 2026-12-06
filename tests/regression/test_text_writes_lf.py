"""Text artifacts are written with LF on every platform: hashes, byte-identical rebuilds and
evidence diffs must not depend on the OS (Principle V, SC-207). Every ``write_text`` call in
``pare`` therefore passes ``newline=``."""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "pare"


def test_every_write_text_declares_newline() -> None:
    missing = []
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "write_text"
                and not any(k.arg == "newline" for k in node.keywords)
            ):
                missing.append(f"{path.relative_to(SRC).as_posix()}:{node.lineno}")
    assert missing == []
