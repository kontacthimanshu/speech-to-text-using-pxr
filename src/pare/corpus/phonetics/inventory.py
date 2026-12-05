"""Phoneme inventory, dialect maps and lexicon snapshots (FR-013, research R-010)."""

from __future__ import annotations

import re
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any

from pare.errors import ConfigError, CorpusRefused

PHONE_CLASSES = ("vowel", "diphthong", "plosive", "fricative", "affricate", "nasal", "approximant")
_ARPABET = re.compile(r"^([A-Z]+)([012])?$")


@dataclass(frozen=True)
class Phone:
    symbol: str
    ipa: str
    espeak: str
    phone_class: str
    voicing: str


@dataclass(frozen=True)
class PhonemeInventory:
    inventory_id: str
    version: str
    language: str
    phones: tuple[Phone, ...]
    differences_from_ipa: tuple[str, ...]

    @property
    def symbols(self) -> frozenset[str]:
        return frozenset(p.symbol for p in self.phones)

    @property
    def by_symbol(self) -> dict[str, Phone]:
        return {p.symbol: p for p in self.phones}

    def validate_symbols(self, symbols: Iterable[str], *, where: str = "phones") -> None:
        unknown = [s for s in symbols if s not in self.symbols]
        if unknown:
            raise CorpusRefused(
                "E-CORPUS-PHONE",
                "phone symbols outside the declared inventory",
                field=where,
                found=" ".join(unknown),
                required=f"symbols of {self.inventory_id}",
            )

    def to_espeak(self, symbols: Iterable[str]) -> str:
        """eSpeak NG phoneme mnemonics for ``[[...]]`` input."""
        table = self.by_symbol
        return "".join(table[s].espeak for s in symbols)


@dataclass(frozen=True)
class Pronunciation:
    phones: tuple[str, ...]
    stress: tuple[int | None, ...]


@dataclass(frozen=True)
class DialectMapping:
    symbol: str
    realisation_ipa: str
    note: str


@dataclass(frozen=True)
class DialectMap:
    dialect_id: str
    base_inventory: str
    status: str
    mappings: tuple[DialectMapping, ...]


@dataclass(frozen=True)
class Lexicon:
    lexicon_id: str
    inventory: str
    source: str
    cmudict_revision: str
    licence: str
    entries: dict[str, list[Pronunciation]] = field(default_factory=dict)

    def pronunciations(self, word: str) -> list[Pronunciation]:
        return self.entries.get(word, [])


def parse_arpabet(text: str) -> Pronunciation:
    phones: list[str] = []
    stress: list[int | None] = []
    for token in text.split():
        match = _ARPABET.match(token)
        if match is None:
            raise CorpusRefused(
                "E-CORPUS-PHONE", "not an ARPAbet token", found=token, required="SYMBOL[0-2]"
            )
        phones.append(match.group(1))
        stress.append(int(match.group(2)) if match.group(2) is not None else None)
    return Pronunciation(tuple(phones), tuple(stress))


def _data_file(name: str) -> Path:
    path = Path(str(resources.files("pare.corpus.phonetics").joinpath("data", f"{name}.toml")))
    if not path.is_file():
        raise ConfigError(
            "E-CONFIG-INVALID",
            "unknown phonetic resource",
            found=name,
            required="a resource under pare/corpus/phonetics/data",
        )
    return path


def _load(name_or_path: str) -> dict[str, Any]:
    path = Path(name_or_path) if name_or_path.endswith(".toml") else _data_file(name_or_path)
    return tomllib.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=8)
def load_inventory(inventory_id: str = "en-US-arpabet39-v1") -> PhonemeInventory:
    raw = _load(inventory_id)
    phones = tuple(
        Phone(p["symbol"], p["ipa"], p["espeak"], p["class"], p["voicing"]) for p in raw["phones"]
    )
    symbols = [p.symbol for p in phones]
    if len(set(symbols)) != len(symbols) or any(p.phone_class not in PHONE_CLASSES for p in phones):
        raise ConfigError(
            "E-CONFIG-INVALID",
            "inventory has duplicate symbols or unknown classes",
            found=inventory_id,
            required="unique symbols, known classes",
        )
    return PhonemeInventory(
        raw["inventory_id"],
        raw["version"],
        raw["language"],
        phones,
        tuple(raw["differences_from_ipa"]),
    )


@lru_cache(maxsize=8)
def load_dialect_map(dialect_id: str) -> DialectMap:
    raw = _load(dialect_id)
    mappings = tuple(
        DialectMapping(m["symbol"], m["realisation_ipa"], m.get("note", ""))
        for m in raw["mappings"]
    )
    return DialectMap(raw["dialect_id"], raw["base_inventory"], raw["status"], mappings)


@lru_cache(maxsize=8)
def load_lexicon(lexicon_id: str = "lexicon-smoke") -> Lexicon:
    raw = _load(lexicon_id)
    inventory = load_inventory(raw["inventory"])
    entries: dict[str, list[Pronunciation]] = {}
    for word, prons in raw["entries"].items():
        parsed = [parse_arpabet(p) for p in prons]
        for pron in parsed:
            inventory.validate_symbols(pron.phones, where=f"lexicon.{word}")
        entries[word] = parsed
    return Lexicon(
        raw["lexicon_id"],
        raw["inventory"],
        raw["source"],
        raw["cmudict_revision"],
        raw["licence"],
        entries,
    )
