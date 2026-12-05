"""Content store rooted at the data directory, with atomic temp-file + rename writes.

A write goes to a temporary file in the destination directory and is renamed into place only after
the bytes are complete, so a crash or exception never leaves a partial file under its final name.
Paths are always relative to the root and may not escape it (FR-047).
"""

from __future__ import annotations

import contextlib
import os
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from pare.config.loader import is_absolute_like
from pare.errors import ConfigError, PareError
from pare.provenance.hashing import sha256_bytes, sha256_file


class ContentStore:
    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).resolve()

    # -- paths ---------------------------------------------------------------------------------
    def path(self, rel: str | PurePosixPath) -> Path:
        text = str(rel).replace("\\", "/")
        if not text or is_absolute_like(text):
            raise PareError("E-STORE-PATH", "store paths must be relative", found=text)
        parts = PurePosixPath(text).parts
        if any(part == ".." for part in parts):
            raise PareError("E-STORE-PATH", "store path escapes the root", found=text)
        # Lexical join (".." and absolute parts are already refused); resolving a path that does
        # not exist yet is unreliable on Windows while another thread creates its parents.
        full = self.root.joinpath(*parts)
        if full.exists() or full.is_symlink():
            real = full.resolve()
            if real != self.root and self.root not in real.parents:
                raise PareError("E-STORE-PATH", "store path escapes the root", found=text)
        return full

    def relative(self, full: Path) -> str:
        return full.resolve().relative_to(self.root).as_posix()

    # -- writes --------------------------------------------------------------------------------
    def put(self, rel: str, data: bytes, *, force: bool = False) -> Path:
        return self.put_from(rel, lambda: data, force=force)

    def put_from(self, rel: str, produce: Callable[[], bytes], *, force: bool = False) -> Path:
        target = self.path(rel)
        if target.exists() and not force:
            raise PareError("E-STORE-EXISTS", "refusing to overwrite an existing entry", found=rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        with atomic_write(target) as handle:
            handle.write(produce())
        return target

    # -- reads ---------------------------------------------------------------------------------
    def exists(self, rel: str) -> bool:
        return self.path(rel).is_file()

    def read(self, rel: str) -> bytes:
        return self.path(rel).read_bytes()

    def sha256(self, rel: str) -> str:
        return sha256_file(self.path(rel))

    def delete(self, rel: str) -> None:
        self.path(rel).unlink(missing_ok=True)

    def iter_files(self, prefix: str = "") -> Iterator[str]:
        base = self.path(prefix) if prefix else self.root
        if not base.exists():
            return
        for file in sorted(base.rglob("*")):
            if file.is_file() and not file.name.startswith(".tmp-"):
                yield self.relative(file)

    @staticmethod
    def hash_bytes(data: bytes) -> str:
        return sha256_bytes(data)


@contextlib.contextmanager
def atomic_write(target: Path) -> Iterator[BinaryIO]:
    """Yield a binary handle to a temp file next to ``target``; rename on success only."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-", dir=target.parent)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            yield handle
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, target)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            tmp.unlink()
        raise


def write_bytes_atomic(target: Path, data: bytes, *, force: bool = False) -> Path:
    """Atomically write ``data`` to an arbitrary path (outside a store)."""
    if target.exists() and not force:
        raise ConfigError("E-OUTPUT-EXISTS", "output exists; use --force", found=target.name)
    with atomic_write(target) as handle:
        handle.write(data)
    return target
