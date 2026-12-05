"""Content hashes in the ``sha256:<hex>`` form used by every PARE record."""

from __future__ import annotations

import hashlib
from pathlib import Path

PREFIX = "sha256:"
_CHUNK = 1024 * 1024


def sha256_bytes(data: bytes) -> str:
    return PREFIX + hashlib.sha256(data).hexdigest()


def sha256_file(path: Path | str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(_CHUNK):
            digest.update(chunk)
    return PREFIX + digest.hexdigest()


def hex_of(tagged: str) -> str:
    """Strip the ``sha256:`` prefix."""
    if not tagged.startswith(PREFIX) or len(tagged) != len(PREFIX) + 64:
        raise ValueError(f"not a sha256 tag: {tagged!r}")
    return tagged[len(PREFIX) :]
