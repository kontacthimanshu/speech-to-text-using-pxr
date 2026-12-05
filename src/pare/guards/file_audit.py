"""Record which files are opened during an operation (``pxr decode --json`` ``files_opened``)."""

from __future__ import annotations

import os
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

_LOCK = threading.Lock()
_ACTIVE: list[list[str]] = []
_INSTALLED = False


def _hook(event: str, args: tuple[Any, ...]) -> None:
    if event != "open" or not _ACTIVE or not args:
        return
    path = args[0]
    if isinstance(path, (str, bytes, os.PathLike)):
        with _LOCK:
            for sink in _ACTIVE:
                sink.append(os.fsdecode(path))


@contextmanager
def record_opens() -> Iterator[list[str]]:
    """Collect paths passed to ``open`` while the block runs (audit hooks are permanent)."""
    global _INSTALLED
    with _LOCK:
        if not _INSTALLED:
            sys.addaudithook(_hook)
            _INSTALLED = True
        sink: list[str] = []
        _ACTIVE.append(sink)
    try:
        yield sink
    finally:
        with _LOCK:
            _ACTIVE.remove(sink)
