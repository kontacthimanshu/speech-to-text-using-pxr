"""Vocabulary entities (data-model §1): frozen, hashed, homophone-free."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes

_WORD_ID = re.compile(r"^[a-z]+$")
_STRICT = ConfigDict(extra="forbid", frozen=True)


class VocabWord(BaseModel):
    model_config = _STRICT

    word_id: str
    spelling: str
    #: ARPAbet-39 phone sequences (stress removed), at least one.
    pronunciations: list[list[str]] = Field(min_length=1)
    confusable_with: list[str] = Field(default_factory=list)
    #: Rights-record ids covering licensed human recordings of this word (may be empty).
    human_sources: list[str] = Field(default_factory=list)

    @field_validator("word_id")
    @classmethod
    def _lower_ascii(cls, value: str) -> str:
        if not _WORD_ID.match(value):
            raise ValueError("word_id must be lowercase ASCII letters")
        return value


class Vocabulary(BaseModel):
    model_config = _STRICT

    vocabulary_id: str = Field(min_length=1)
    version: str
    lexicon: str
    words: list[VocabWord] = Field(min_length=1)
    oov_words: list[str] = Field(default_factory=list)
    #: ``sha256`` of the canonical JSON of every other field.
    content_sha256: str = ""

    @property
    def word_ids(self) -> list[str]:
        return [w.word_id for w in self.words]

    def word(self, word_id: str) -> VocabWord:
        for w in self.words:
            if w.word_id == word_id:
                return w
        raise KeyError(word_id)

    def computed_sha256(self) -> str:
        return sha256_bytes(
            canonical_json(self.model_dump(mode="json", exclude={"content_sha256"}))
        )

    def with_hash(self) -> Vocabulary:
        return self.model_copy(update={"content_sha256": self.computed_sha256()})
