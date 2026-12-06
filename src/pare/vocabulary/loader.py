"""Load and validate vocabularies (contracts/python-api.md ``pare.vocabulary``)."""

from __future__ import annotations

import tomllib
from importlib import resources
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from pare.corpus.phonetics import Lexicon, load_lexicon
from pare.errors import ConfigError, VocabularyRefused
from pare.vocabulary.model import Vocabulary, VocabWord

#: Where each loaded vocabulary came from, so its lexicon reference can be resolved later.
_SOURCE_DIRS: dict[str, Path] = {}


def _data_dir() -> Path:
    return Path(str(resources.files("pare.vocabulary").joinpath("data")))


def _vocabulary_file(id_or_path: str | Path) -> Path:
    text = str(id_or_path)
    path = Path(text) if text.endswith(".toml") else _data_dir() / f"{text}.toml"
    if not path.is_file():
        raise ConfigError(
            "E-CONFIG-INVALID",
            "unknown vocabulary",
            field="vocabulary",
            found=path.name,
            required="a vocabulary id under pare/vocabulary/data or a .toml path",
        )
    return path


def _lexicon_for(reference: str, base: Path) -> Lexicon:
    if reference.endswith(".toml"):
        return load_lexicon(str(base / reference))
    packaged = _data_dir() / f"{reference}.toml"
    if packaged.is_file():
        return load_lexicon(str(packaged))
    return load_lexicon(reference)


def phones(lexicon: Lexicon, word: str) -> list[list[str]]:
    """Stress-free ARPAbet phone sequences of ``word`` (empty if the lexicon lacks it)."""
    return [list(p.phones) for p in lexicon.pronunciations(word)]


def vocabulary_lexicon(vocabulary: Vocabulary) -> Lexicon:
    base = _SOURCE_DIRS.get(vocabulary.content_sha256, _data_dir())
    return _lexicon_for(vocabulary.lexicon, base)


def _refuse(code: str, message: str, **kw: Any) -> VocabularyRefused:
    return VocabularyRefused(code, message, **kw)


def validate_vocabulary(vocabulary: Vocabulary, lexicon: Lexicon) -> None:
    """Refuse homophones, unresolved references and OOV words that clash with the vocabulary."""
    ids = vocabulary.word_ids
    if len(set(ids)) != len(ids):
        dup = next(w for w in ids if ids.count(w) > 1)
        raise _refuse("E-VOCAB-REF", "duplicate word_id", field="words", found=dup)
    known = set(ids)
    owner: dict[tuple[str, ...], str] = {}
    for word in vocabulary.words:
        if not lexicon.pronunciations(word.word_id):
            raise _refuse(
                "E-VOCAB-REF",
                "vocabulary word has no lexicon entry",
                field=f"words.{word.word_id}",
                found=word.word_id,
                required=f"an entry in {lexicon.lexicon_id}",
            )
        for other in word.confusable_with:
            if other not in known or other == word.word_id:
                raise _refuse(
                    "E-VOCAB-REF",
                    "confusable reference does not name another vocabulary word",
                    field=f"words.{word.word_id}.confusable_with",
                    found=other,
                    required="a word_id of this vocabulary",
                )
        for pron in word.pronunciations:
            key = tuple(pron)
            if key in owner and owner[key] != word.word_id:
                raise _refuse(
                    "E-VOCAB-HOMOPHONE",
                    "two vocabulary words share a pronunciation",
                    field=f"words.{word.word_id}",
                    found=f"{owner[key]} / {word.word_id}: {' '.join(pron)}",
                    required="no homophones inside the vocabulary",
                )
            owner[key] = word.word_id
    for oov in vocabulary.oov_words:
        if oov in known:
            raise _refuse(
                "E-VOCAB-OOV",
                "an OOV word is also a vocabulary word",
                field="oov_words",
                found=oov,
                required="disjoint from words",
            )
        prons = phones(lexicon, oov)
        if not prons:
            raise _refuse(
                "E-VOCAB-REF",
                "OOV word has no lexicon entry",
                field="oov_words",
                found=oov,
                required=f"an entry in {lexicon.lexicon_id}",
            )
        for pron in prons:
            if tuple(pron) in owner:
                raise _refuse(
                    "E-VOCAB-OOV",
                    "an OOV word shares a pronunciation with a vocabulary word",
                    field="oov_words",
                    found=f"{oov} / {owner[tuple(pron)]}: {' '.join(pron)}",
                    required="no OOV homophone of a vocabulary word",
                )


def load_vocabulary(id_or_path: str | Path) -> Vocabulary:
    """Load a vocabulary by id (``pare/vocabulary/data``) or TOML path, then validate it."""
    path = _vocabulary_file(id_or_path)
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(
            "E-CONFIG-INVALID", f"vocabulary is not TOML: {exc}", found=path.name
        ) from exc
    lexicon = _lexicon_for(str(raw.get("lexicon", "")), path.parent)
    declared = raw.pop("word_count", None)
    words = []
    for entry in raw.get("words", []):
        word_id = str(entry.get("word_id", ""))
        words.append({"spelling": word_id, **entry, "pronunciations": phones(lexicon, word_id)})
    missing = [w["word_id"] for w in words if not w["pronunciations"]]
    if missing:
        raise _refuse(
            "E-VOCAB-REF",
            "vocabulary word has no lexicon entry",
            field="words",
            found=",".join(missing),
            required=f"entries in {lexicon.lexicon_id}",
        )
    try:
        vocabulary = Vocabulary.model_validate(
            {**raw, "words": [VocabWord.model_validate(w) for w in words]}
        ).with_hash()
    except ValidationError as exc:
        first = exc.errors()[0]
        raise ConfigError(
            "E-CONFIG-INVALID",
            f"invalid vocabulary: {first['msg']}",
            field=".".join(str(p) for p in first["loc"]),
            found=path.name,
            required="data-model §1",
        ) from exc
    if declared is not None and declared != len(vocabulary.words):
        raise ConfigError(
            "E-CONFIG-INVALID",
            "vocabulary word count differs from its declared word_count",
            field="word_count",
            found=len(vocabulary.words),
            required=declared,
        )
    validate_vocabulary(vocabulary, lexicon)
    _SOURCE_DIRS[vocabulary.content_sha256] = path.parent
    return vocabulary
