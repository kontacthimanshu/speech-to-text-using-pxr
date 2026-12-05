"""T075 - phoneme inventory en-US-arpabet39-v1, dialect map and lexicon snapshot (FR-013)."""

from __future__ import annotations

import pytest

from pare.corpus.phonetics import load_dialect_map, load_inventory, load_lexicon, parse_arpabet
from pare.errors import CorpusRefused

CLASSES = {"vowel", "diphthong", "plosive", "fricative", "affricate", "nasal", "approximant"}


def test_inventory_has_39_unique_annotated_phones() -> None:
    inv = load_inventory("en-US-arpabet39-v1")
    symbols = [p.symbol for p in inv.phones]
    assert len(symbols) == 39 and len(set(symbols)) == 39
    for phone in inv.phones:
        assert phone.ipa and phone.espeak and phone.phone_class in CLASSES
        assert phone.voicing in {"voiced", "unvoiced"}
    assert inv.differences_from_ipa


def test_every_principle_iii_class_is_represented() -> None:
    inv = load_inventory("en-US-arpabet39-v1")
    assert {p.phone_class for p in inv.phones} == CLASSES
    # voiced/unvoiced pairs among obstruents
    by = inv.by_symbol
    for voiced, unvoiced in (
        ("B", "P"),
        ("D", "T"),
        ("G", "K"),
        ("V", "F"),
        ("Z", "S"),
        ("JH", "CH"),
    ):
        assert by[voiced].voicing == "voiced" and by[unvoiced].voicing == "unvoiced"
        assert by[voiced].phone_class == by[unvoiced].phone_class


def test_validate_symbols() -> None:
    inv = load_inventory("en-US-arpabet39-v1")
    inv.validate_symbols(["B", "AE", "T"])
    with pytest.raises(CorpusRefused) as info:
        inv.validate_symbols(["B", "AX", "T"])
    assert info.value.code == "E-CORPUS-PHONE"


def test_lexicon_uses_inventory_symbols_and_keeps_stress_separate() -> None:
    inv = load_inventory("en-US-arpabet39-v1")
    lex = load_lexicon("lexicon-smoke")
    assert lex.inventory == inv.inventory_id
    assert lex.cmudict_revision  # recorded (may be "unverified"; never silently absent)
    for word, prons in lex.entries.items():
        assert prons, word
        for pron in prons:
            assert set(pron.phones) <= inv.symbols
            assert len(pron.stress) == len(pron.phones)
    seven = lex.entries["seven"][0]
    assert seven.phones == ("S", "EH", "V", "AH", "N")
    assert seven.stress == (None, 1, None, 0, None)


def test_parse_arpabet() -> None:
    pron = parse_arpabet("JH AH1 JH")
    assert pron.phones == ("JH", "AH", "JH") and pron.stress == (None, 1, None)


def test_dialect_map_is_marked_draft() -> None:
    dialect = load_dialect_map("en-IN-v0")
    assert dialect.status == "draft" and dialect.base_inventory == "en-US-arpabet39-v1"
    assert {m.symbol for m in dialect.mappings} <= load_inventory("en-US-arpabet39-v1").symbols
