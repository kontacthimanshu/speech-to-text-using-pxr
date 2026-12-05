"""Phonetic resources: inventory, dialect maps, lexicon snapshot (FR-013)."""

from pare.corpus.phonetics.inventory import (
    PHONE_CLASSES,
    DialectMap,
    Lexicon,
    Phone,
    PhonemeInventory,
    Pronunciation,
    load_dialect_map,
    load_inventory,
    load_lexicon,
    parse_arpabet,
)

__all__ = [
    "PHONE_CLASSES",
    "DialectMap",
    "Lexicon",
    "Phone",
    "PhonemeInventory",
    "Pronunciation",
    "load_dialect_map",
    "load_inventory",
    "load_lexicon",
    "parse_arpabet",
]
