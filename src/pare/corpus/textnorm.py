"""Frozen text normaliser ``pare-textnorm-v1`` (contracts/corpus-manifest.md §1)."""

from __future__ import annotations

import re
import unicodedata

TEXTNORM_ID = "pare-textnorm-v1"
_APOSTROPHES = {"\u2019": "'", "\u2018": "'", "\u02bc": "'"}
_SPACE = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    """NFC, lowercase, strip punctuation except apostrophes, collapse whitespace."""
    value = unicodedata.normalize("NFC", text)
    for src, dst in _APOSTROPHES.items():
        value = value.replace(src, dst)
    value = value.lower()
    kept = [
        ch
        for ch in value
        if ch == "'"
        or not (
            unicodedata.category(ch).startswith("P") or unicodedata.category(ch).startswith("S")
        )
    ]
    return _SPACE.sub(" ", "".join(kept)).strip()
