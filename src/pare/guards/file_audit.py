"""Record which files are opened (``pxr decode --json`` ``files_opened``, SC-208) and which
network operations are attempted (offline end-to-end check, SC-205) during an operation."""

from __future__ import annotations

import os
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

#: Interpreter reads (source for tracebacks/coverage tracing, bytecode) are not data inputs.
CODE_SUFFIXES = (".py", ".pyc", ".pyd", ".so", ".dll")

_LOCK = threading.Lock()
_ACTIVE: list[list[str]] = []
_NET_ACTIVE: list[list[str]] = []
_INSTALLED = False


def _hook(event: str, args: tuple[Any, ...]) -> None:
    if event.startswith("socket.") and _NET_ACTIVE:
        with _LOCK:
            for sink in _NET_ACTIVE:
                sink.append(event)
        return
    if event != "open" or not _ACTIVE or not args:
        return
    path = args[0]
    if isinstance(path, (str, bytes, os.PathLike)):
        with _LOCK:
            for sink in _ACTIVE:
                sink.append(os.fsdecode(path))


def _install() -> None:
    global _INSTALLED
    if not _INSTALLED:
        sys.addaudithook(_hook)
        _INSTALLED = True


@contextmanager
def record_opens() -> Iterator[list[str]]:
    """Collect paths passed to ``open`` while the block runs (audit hooks are permanent)."""
    with _LOCK:
        _install()
        sink: list[str] = []
        _ACTIVE.append(sink)
    try:
        yield sink
    finally:
        with _LOCK:
            _ACTIVE.remove(sink)


@contextmanager
def record_network() -> Iterator[list[str]]:
    """Collect ``socket.*`` audit events (connect, getaddrinfo, ...) while the block runs."""
    with _LOCK:
        _install()
        sink: list[str] = []
        _NET_ACTIVE.append(sink)
    try:
        yield sink
    finally:
        with _LOCK:
            _NET_ACTIVE.remove(sink)


def data_files_opened(opened: list[str]) -> list[str]:
    """File names opened during a block, excluding interpreter source/bytecode reads."""
    return sorted({os.path.basename(p) for p in opened if not p.endswith(CODE_SUFFIXES)})
