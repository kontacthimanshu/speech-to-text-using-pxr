"""PXR1 framing and lexing (pxr-format.md §1, §3.3).

Separators are exactly space, tab and LF. CR anywhere, a UTF-8 BOM or invalid UTF-8 is refused
(R-17). Positions are reported as line, column and byte offset of the original document.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

from pare.errors import PxrRefused

_LEXEME = re.compile(r"[^ \t\n]+|\n")
_SPLIT = re.compile(r"[ \t\n]+")


def refuse(
    rule: str, message: str, *, found: object, required: object, field: str = "document"
) -> PxrRefused:
    return PxrRefused(
        "E-PXR-SYNTAX",
        f"{message} ({rule})",
        field=field,
        found=found,
        required=required,
        rule=rule,
    )


@dataclass(frozen=True)
class Lexeme:
    text: str  # "\n" for a line break
    start: int  # character index

    @property
    def is_break(self) -> bool:
        return self.text == "\n"


def decode_text(data: bytes) -> str:
    if data.startswith(b"\xef\xbb\xbf"):
        raise refuse(
            "R-17",
            "document starts with a UTF-8 byte-order mark",
            found="BOM",
            required="UTF-8 without BOM, byte 0",
        )
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise refuse(
            "R-17",
            f"document is not valid UTF-8 at byte {exc.start}",
            found=f"byte 0x{data[exc.start]:02X}",
            required="UTF-8",
        ) from exc
    cr = text.find("\r")
    if cr >= 0:
        raise refuse(
            "R-17",
            f"carriage return at {where(text, cr)}",
            found="CR",
            required="LF line endings only",
        )
    return text


def where(text: str, index: int) -> str:
    line = text.count("\n", 0, index) + 1
    column = index - (text.rfind("\n", 0, index) + 1) + 1
    byte = len(text[:index].encode("utf-8"))
    return f"line {line}, column {column}, byte {byte}"


def lexemes(text: str) -> Iterator[Lexeme]:
    for match in _LEXEME.finditer(text):
        yield Lexeme(match.group(0), match.start())


def split_words(body: str) -> list[str]:
    return [w for w in _SPLIT.split(body) if w]


def word_position(text: str, body_start: int, index: int) -> str:
    """Position of the ``index``-th word of the pixel-data region (computed only on refusal)."""
    for count, match in enumerate(re.finditer(r"[^ \t\n]+", text[body_start:])):
        if count == index:
            return where(text, body_start + match.start())
    return where(text, len(text))
