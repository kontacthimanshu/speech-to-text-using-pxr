"""Strict PXR1 decoder (pxr-format.md §2-§3, §7; mirrors cssimg 876c7ce PxrParser).

Cell bounds are computed with Python integers over the parsed token list before anything is
expanded, so a hostile repetition count is refused (R-12) without allocation.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from pare.errors import PxrRefused
from pare.pxr.native.lexer import (
    decode_text,
    lexemes,
    refuse,
    split_words,
    where,
    word_position,
)
from pare.pxr.port import PxrLimits

INT32_MAX = 2**31 - 1
INT64_MAX = 2**63 - 1
_HEX = frozenset("0123456789ABCDEF")
_LOWER_HEX = frozenset("abcdef")


def _digits(text: str) -> bool:
    return bool(text) and text.isascii() and text.isdigit()


def _hex_value(word: str, width: int) -> int:
    """PxrHex.Parse: R-06 wrong width, R-07 invalid character."""
    if len(word) != width:
        raise refuse(
            "R-06",
            f"expected {width} hex digits, found {len(word)} in '{word[:16]}'",
            found=len(word),
            required=width,
        )
    for i, ch in enumerate(word):
        if ch not in _HEX:
            hint = " (lowercase hex is outside PXR1)" if ch in _LOWER_HEX else ""
            raise refuse(
                "R-07",
                f"invalid character '{ch}' at position {i} of '{word}'{hint}",
                found=ch,
                required="0-9 A-F",
            )
    value = int(word, 16)
    return value if width == 8 else (value << 8) | 0xFF


class _Header:
    def __init__(self, text: str, limits: PxrLimits) -> None:
        stream = lexemes(text)
        self.end = 0

        def line(what: str, rule: str) -> tuple[str, int]:
            first = next(stream, None)
            if first is None:
                raise refuse(
                    "R-16", f"document ends before {what}", found="end of document", required=what
                )
            if first.is_break:
                raise refuse(
                    "R-16",
                    f"empty line where {what} was expected at {where(text, first.start)}",
                    found="empty line",
                    required=what,
                )
            nxt = next(stream, None)
            if nxt is None:
                raise refuse(
                    "R-16",
                    f"document ends after {what}",
                    found="no line feed",
                    required="header line ended by LF and pixel data",
                )
            if not nxt.is_break:
                raise refuse(
                    rule,
                    f"expected {what} alone on its line, found '{nxt.text[:16]}' "
                    f"at {where(text, nxt.start)}",
                    found=nxt.text[:16],
                    required=f"{what} only",
                )
            self.end = nxt.start + 1
            return first.text, first.start

        magic, at = line("the version marker", "R-01")
        if magic != "PXR1":
            is_version = magic.startswith("PXR") and _digits(magic[3:])
            rule = "R-02" if is_version else "R-01"
            raise refuse(
                rule,
                f"unsupported or missing version marker at {where(text, at)}",
                found=magic[:16],
                required="PXR1",
            )
        dims, at = line("the dimensions", "R-03")
        width_text, comma, height_text = dims.partition(",")
        if not comma:
            raise refuse(
                "R-03",
                f"dimensions '{dims[:32]}' have no comma at {where(text, at)}",
                found=dims[:32],
                required="width,height",
            )
        sizes = []
        for which, value in (("width", width_text), ("height", height_text)):
            if not _digits(value) or int(value) > INT32_MAX:
                raise refuse(
                    "R-03",
                    f"{which} '{value[:16]}' is not a decimal integer",
                    found=value[:16],
                    required="unsigned decimal integer",
                    field=which,
                )
            sizes.append(int(value))
        fmt, at = line("the pixel format", "R-05")
        if fmt not in ("RGB", "RGBA"):
            raise refuse(
                "R-05",
                f"pixel format '{fmt[:16]}' at {where(text, at)}",
                found=fmt[:16],
                required="RGB | RGBA",
            )
        self.format = fmt
        self.width, self.height = sizes
        for side, size in (("width", self.width), ("height", self.height)):
            if size <= 0:
                raise refuse("R-03", f"{side} is zero", found=size, required=">= 1", field=side)
            if size > limits.max_dimension:
                raise PxrRefused(
                    "E-PXR-SYNTAX",
                    f"{side} {size} exceeds the limit (R-04)",
                    field=side,
                    found=size,
                    required=f"<= {limits.max_dimension}",
                    rule="R-04",
                )
        self.literal_width = 6 if fmt == "RGB" else 8


def _palette(word: str, literal_width: int) -> list[int]:
    body = word[2:]
    if not body:
        raise refuse("R-08", "palette line declares no entries", found="P:", required=">= 1 entry")
    entries = body.split(",")
    if any(not e for e in entries):
        raise refuse(
            "R-08",
            "palette has an empty entry",
            found=word[:40],
            required="comma-separated literals",
        )
    return [_hex_value(e, literal_width) for e in entries]


def _classify(word: str, literal_width: int) -> tuple[int, int]:
    """Return ``(code, count)``: code >= 0 literal (packed RGBA), < 0 reference -(i+1)."""
    if word.startswith("*"):
        colon = word.find(":")
        if colon < 0:
            raise refuse(
                "R-11",
                f"repetition '{word[:24]}' has no colon",
                found=word[:24],
                required="*count:value",
            )
        if colon == len(word) - 1:
            raise refuse(
                "R-15",
                f"repetition '{word[:24]}' has no value",
                found=word[:24],
                required="*count:value",
            )
        count_text = word[1:colon]
        if not _digits(count_text) or int(count_text) > INT64_MAX:
            raise refuse(
                "R-11",
                f"repetition count '{count_text[:24]}' is not a positive 64-bit decimal integer",
                found=count_text[:24],
                required="1..9223372036854775807",
            )
        code, _ = _value(word[colon + 1 :], literal_width)
        count = int(count_text)
        if count < 1:
            raise refuse("R-11", "repetition count is zero", found=0, required=">= 1")
        return code, count
    return _value(word, literal_width)


def _value(word: str, literal_width: int) -> tuple[int, int]:
    if word.startswith("@"):
        index = word[1:]
        if not _digits(index) or int(index) > INT32_MAX:
            raise refuse(
                "R-09",
                f"palette reference '{word[:24]}' is not a decimal index",
                found=word[:24],
                required="@index",
            )
        return -(int(index) + 1), 1
    shaped = len(word) == literal_width or all(c in _HEX for c in word)
    if not shaped:
        raise refuse(
            "R-15",
            f"token '{word[:24]}' is not a literal, reference or repetition",
            found=word[:24],
            required="literal | @index | *count:value",
        )
    return _hex_value(word, literal_width), 1


def _with_position(exc: PxrRefused, position: str) -> PxrRefused:
    return PxrRefused(
        exc.code,
        f"{exc.message} at {position}",
        field=exc.field,
        found=exc.found,
        required=exc.required,
        rule=exc.rule,
    )


def decode_pxr(data: bytes, limits: PxrLimits) -> NDArray[np.uint8]:
    """Decode a PXR1 document to ``uint8[H, W, C]`` (C = 3 for RGB, 4 for RGBA)."""
    if len(data) > limits.max_bytes:
        raise PxrRefused(
            "E-PXR-DIMENSION",
            "document exceeds the byte limit",
            field="document",
            found=len(data),
            required=f"<= {limits.max_bytes}",
        )
    if not data:
        raise refuse("R-16", "document is empty", found="0 bytes", required="header + pixels")
    text = decode_text(data)
    header = _Header(text, limits)
    total = header.width * header.height
    words = split_words(text[header.end :])
    palette: list[int] | None = None
    first = 0
    if words and words[0].startswith("P:"):
        try:
            palette = _palette(words[0], header.literal_width)
        except PxrRefused as exc:
            raise _with_position(exc, word_position(text, header.end, 0)) from None
        first = 1
    if first >= len(words):
        raise refuse(
            "R-16",
            f"no pixel data for a {header.width}x{header.height} image; ends at byte {len(data)}",
            found="header only",
            required=f"{total} cells",
        )
    tokens = words[first:]
    code_of: dict[str, int] = {}
    count_of: dict[str, int] = {}
    errors: dict[str, PxrRefused] = {}
    for word in dict.fromkeys(tokens):
        try:
            code_of[word], count_of[word] = _classify(word, header.literal_width)
        except PxrRefused as exc:
            errors[word] = exc
            code_of[word], count_of[word] = 0, 0
    n = len(tokens)
    cap = total + 1
    counts = np.fromiter((min(count_of[w], cap) for w in tokens), dtype=np.int64, count=n)
    bad_index = n
    if errors:
        bad_index = next(i for i, w in enumerate(tokens) if w in errors)
    over = np.flatnonzero(np.cumsum(counts) > total)
    over_index = int(over[0]) if over.size else n
    if bad_index < n and bad_index <= over_index:
        refusal = errors[tokens[bad_index]]
        raise _with_position(refusal, word_position(text, header.end, first + bad_index)) from None
    if over_index < n:
        word = tokens[over_index]
        covered = int(counts[:over_index].sum())
        position = word_position(text, header.end, first + over_index)
        if word.startswith("*"):
            raise refuse(
                "R-12",
                f"repetition claims {count_of[word]} cells but only "
                f"{total - covered} remain at {position}",
                found=count_of[word],
                required=f"<= {total - covered}",
            )
        raise refuse(
            "R-14",
            f"token is cell {covered + 1} of {total} at {position}",
            found=covered + 1,
            required=f"<= {total} cells",
        )
    covered = int(counts.sum())
    if covered < total:
        raise refuse(
            "R-13",
            f"pixel data covers {covered} of {total} cells; document ends at byte {len(data)}",
            found=covered,
            required=total,
        )
    codes = np.fromiter((code_of[w] for w in tokens), dtype=np.int64, count=n)
    refs = codes < 0
    if refs.any():
        first_ref = int(np.flatnonzero(refs)[0])
        if palette is None:
            position = word_position(text, header.end, first + first_ref)
            raise refuse(
                "R-10",
                f"palette reference without a palette at {position}",
                found=tokens[first_ref][:24],
                required="a palette line",
            )
        out_of_range = np.flatnonzero(refs & (-codes - 1 >= len(palette)))
        if out_of_range.size:
            k = int(out_of_range[0])
            position = word_position(text, header.end, first + k)
            raise refuse(
                "R-09",
                f"reference {tokens[k][:24]} out of range at {position}",
                found=int(-codes[k] - 1),
                required=f"< {len(palette)}",
            )
        table = np.asarray(palette, dtype=np.int64)
        codes = np.where(refs, table[np.where(refs, -codes - 1, 0)], codes)
    packed = np.repeat(codes.astype(np.uint32), counts)
    channels = 3 if header.format == "RGB" else 4
    out = np.empty((total, channels), dtype=np.uint8)
    for c, shift in enumerate((24, 16, 8, 0)[:channels]):
        out[:, c] = (packed >> np.uint32(shift)) & np.uint32(0xFF)
    return out.reshape(header.height, header.width, channels)
