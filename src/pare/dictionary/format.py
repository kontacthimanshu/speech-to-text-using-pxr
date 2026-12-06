"""``pare-pxrdict`` v1 writer and reader (contracts/dictionary-format.md, data-model §3).

A dictionary is a directory with ``dictionary.json`` (compact canonical JSON) and ``templates.u8``
(the decoded PXR gray blocks, C-order ``uint8[n_mels, n_frames]``, concatenated in template order).
``content_sha256 = sha256(json with header.content_sha256 = "" || templates.u8)``.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any, Literal

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pare.config.schemas import RecognitionLimits
from pare.errors import DictionaryRefused, RecognitionRefused
from pare.provenance.hashing import sha256_bytes
from pare.provenance.store import write_bytes_atomic

FORMAT = "pare-pxrdict"
FORMAT_VERSION = 1
JSON_NAME = "dictionary.json"
BLOB_NAME = "templates.u8"
SUFFIX = ".pxrdict"

_STRICT = ConfigDict(extra="forbid", frozen=True)


class DictionaryHeader(BaseModel):
    model_config = _STRICT

    format: Literal["pare-pxrdict"] = "pare-pxrdict"
    format_version: Literal[1] = 1
    dictionary_id: str = Field(min_length=1)
    vocabulary_id: str
    vocabulary_sha256: str
    split_id: str
    split_frozen_sha256: str
    feature_config_id: str
    mapping_id: str
    template_rule: str = "all-reference-v1"
    builder_version: str
    n_templates: int = Field(default=0, ge=0)
    n_words: int = Field(default=0, ge=0)
    partial: bool = False
    content_sha256: str = ""


class TemplateEntry(BaseModel):
    model_config = _STRICT

    template_id: str
    word_id: str
    voice_id: str
    identity_group: str
    source_type: str
    sample_id: str
    pxr_sha256: str
    n_mels: int = Field(ge=1)
    n_frames: int = Field(ge=1)
    offset: int = Field(ge=0)

    @property
    def size(self) -> int:
        return self.n_mels * self.n_frames

    @property
    def sort_key(self) -> tuple[str, str, str]:
        return (self.word_id, self.voice_id, self.sample_id)


def dictionary_json(doc: dict[str, Any]) -> bytes:
    """Compact canonical JSON: sorted keys, ``(",", ":")`` separators, LF, trailing newline."""
    text = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return (text + "\n").encode("utf-8")


def _document(header: DictionaryHeader, templates: Sequence[TemplateEntry]) -> dict[str, Any]:
    return {
        "header": header.model_dump(mode="json"),
        "templates": [t.model_dump(mode="json") for t in templates],
    }


def content_hash(header: DictionaryHeader, templates: Sequence[TemplateEntry], blob: bytes) -> str:
    unhashed = header.model_copy(update={"content_sha256": ""})
    return sha256_bytes(dictionary_json(_document(unhashed, templates)) + blob)


def write_dictionary(
    path: Path,
    header: DictionaryHeader,
    templates: Sequence[tuple[TemplateEntry, NDArray[np.uint8]]],
    *,
    force: bool = False,
) -> DictionaryHeader:
    """Sort, lay out and hash the templates; write both files atomically; return the header."""
    ordered = sorted(templates, key=lambda item: item[0].sort_key)
    entries: list[TemplateEntry] = []
    chunks: list[bytes] = []
    offset = 0
    for entry, block in ordered:
        gray = np.ascontiguousarray(block, dtype=np.uint8)
        if gray.ndim != 2:
            raise ValueError("template blocks are uint8[n_mels, n_frames]")
        n_mels, n_frames = (int(v) for v in gray.shape)
        entries.append(
            entry.model_copy(update={"n_mels": n_mels, "n_frames": n_frames, "offset": offset})
        )
        chunks.append(gray.tobytes())
        offset += n_mels * n_frames
    blob = b"".join(chunks)
    counted = header.model_copy(
        update={
            "n_templates": len(entries),
            "n_words": len({e.word_id for e in entries}),
            "content_sha256": "",
        }
    )
    final = counted.model_copy(update={"content_sha256": content_hash(counted, entries, blob)})
    path.mkdir(parents=True, exist_ok=True)
    write_bytes_atomic(path / BLOB_NAME, blob, force=force)
    write_bytes_atomic(path / JSON_NAME, dictionary_json(_document(final, entries)), force=force)
    return final


@dataclass(frozen=True)
class LoadedDictionary:
    path: Path
    header: DictionaryHeader
    templates: list[TemplateEntry]
    blob: bytes = field(repr=False)

    @cached_property
    def _index(self) -> dict[str, TemplateEntry]:
        return {t.template_id: t for t in self.templates}

    def entry(self, template_id: str) -> TemplateEntry:
        return self._index[template_id]

    def matrix(self, template_id: str) -> NDArray[np.uint8]:
        """The template's decoded PXR gray block ``uint8[n_mels, n_frames]`` (read-only view)."""
        t = self._index[template_id]
        flat = np.frombuffer(self.blob, dtype=np.uint8, count=t.size, offset=t.offset)
        return flat.reshape(t.n_mels, t.n_frames)

    @property
    def word_ids(self) -> list[str]:
        return sorted({t.word_id for t in self.templates})

    def counts_by(self, key: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for t in self.templates:
            value = str(getattr(t, key))
            counts[value] = counts.get(value, 0) + 1
        return dict(sorted(counts.items()))


def _refuse(code: str, message: str, **kw: Any) -> DictionaryRefused:
    return DictionaryRefused(code, message, **kw)


def _limit(message: str, found: Any, required: Any) -> RecognitionRefused:
    return RecognitionRefused(
        "E-LIMIT-DICT", message, field="dictionary", found=found, required=required
    )


def load_dictionary(
    path: Path | str,
    *,
    formal: bool = False,
    expect_vocabulary_sha256: str | None = None,
    limits: RecognitionLimits | None = None,
) -> LoadedDictionary:
    """Read and verify a dictionary; limits are checked from the header before the blob."""
    root = Path(path)
    lim = limits or RecognitionLimits()
    json_path, blob_path = root / JSON_NAME, root / BLOB_NAME
    if not json_path.is_file():
        raise _refuse(
            "E-DICT-VERSION",
            "not a pare-pxrdict directory",
            field="path",
            found=root.name,
            required=f"<id>{SUFFIX}/{JSON_NAME}",
        )
    if json_path.stat().st_size > lim.max_dict_bytes:
        raise _limit("dictionary.json exceeds the byte limit", json_path.stat().st_size, lim)
    try:
        doc = json.loads(json_path.read_bytes().decode("utf-8"))
        raw_header = doc["header"]
        found = (raw_header.get("format"), raw_header.get("format_version"))
    except (UnicodeDecodeError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise _refuse(
            "E-DICT-VERSION", f"unreadable dictionary.json: {exc}", found=root.name
        ) from exc
    if found != (FORMAT, FORMAT_VERSION):
        raise _refuse(
            "E-DICT-VERSION",
            "unsupported dictionary format",
            field="header.format/format_version",
            found=f"{found[0]} {found[1]}",
            required=f"{FORMAT} {FORMAT_VERSION}",
        )
    try:
        header = DictionaryHeader.model_validate(raw_header)
        templates = [TemplateEntry.model_validate(t) for t in doc["templates"]]
    except (ValidationError, KeyError, TypeError) as exc:
        raise _refuse(
            "E-DICT-HASH", f"dictionary.json schema violation: {exc}", found=root.name
        ) from exc
    total = sum(t.size for t in templates)
    if header.n_templates > lim.max_templates or len(templates) > lim.max_templates:
        raise _limit("too many templates", header.n_templates, lim.max_templates)
    if total > lim.max_dict_bytes:
        raise _limit("template blob exceeds the byte limit", total, lim.max_dict_bytes)
    expected_offset = 0
    for t in templates:
        if t.offset != expected_offset:
            raise _refuse("E-DICT-HASH", "template offsets are not contiguous", found=t.template_id)
        expected_offset += t.size
    if len(templates) != header.n_templates or not blob_path.is_file():
        raise _refuse("E-DICT-HASH", "template count or blob missing", found=root.name)
    if blob_path.stat().st_size != total:
        raise _refuse(
            "E-DICT-HASH",
            "blob size differs from the sum of template blocks",
            field=BLOB_NAME,
            found=blob_path.stat().st_size,
            required=total,
        )
    blob = blob_path.read_bytes()
    actual = content_hash(header, templates, blob)
    if actual != header.content_sha256:
        raise _refuse(
            "E-DICT-HASH",
            "dictionary content does not match its hash",
            field="header.content_sha256",
            found=actual,
            required=header.content_sha256,
        )
    if [t.sort_key for t in templates] != sorted(t.sort_key for t in templates):
        raise _refuse("E-DICT-HASH", "templates are not sorted", found=root.name)
    if formal:
        if header.partial:
            raise _refuse(
                "E-DICT-MISSING-WORD",
                "a partial dictionary cannot be used for formal evaluation",
                field="header.partial",
                found=True,
                required=False,
            )
        if expect_vocabulary_sha256 and header.vocabulary_sha256 != expect_vocabulary_sha256:
            raise _refuse(
                "E-DICT-MISSING-WORD",
                "dictionary was built for another vocabulary",
                field="header.vocabulary_sha256",
                found=header.vocabulary_sha256,
                required=expect_vocabulary_sha256,
            )
    return LoadedDictionary(root, header, templates, blob)
