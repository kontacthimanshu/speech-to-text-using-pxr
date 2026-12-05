"""T088 - phonetic and human vocabulary coverage (FR-014, FR-019, US2 scenario 2)."""

from __future__ import annotations

from typing import Any

from pare.corpus.coverage import phonetic_coverage, vocabulary_coverage
from pare.corpus.phonetics import load_inventory


def test_phonetic_coverage_matrix(fake_corpus: Any, small_manifest: Any) -> None:
    inv = load_inventory("en-US-arpabet39-v1")
    report = phonetic_coverage(fake_corpus, inv, small_manifest)
    assert report.label_basis == "intended_phones"
    # "chip" CVC from fake synthetic voices (with independent counts, augmentations separate)
    ch = report.matrix["CH"]["CVC"]["synthetic"]
    assert ch >= 1
    accepted = [
        s
        for s in fake_corpus.samples()
        if s.quality_disposition == "accepted"
        and s.source_type == "synthetic"
        and s.expected_phones
        and "CH" in s.expected_phones
        and s.context_type == "CVC"
    ]
    families = {s.duplicate_family_id or s.sample_id for s in accepted}
    assert ch == len(families)
    # phone classes without any accepted sample are listed as gaps
    covered_classes = {inv.by_symbol[p].phone_class for p in report.matrix}
    assert (
        set(report.gaps)
        == {"vowel", "diphthong", "plosive", "fricative", "affricate", "nasal", "approximant"}
        - covered_classes
    )
    unsupported = {u["target_id"]: u["reason"] for u in report.unsupported_contexts}
    assert "pc-unsupported-initial-ng" in unsupported
    # unsupported contexts are never counted
    assert "NG" not in report.matrix or "CV" not in report.matrix["NG"]


def test_vocabulary_coverage_flags_zero_human_items(fake_corpus: Any, small_manifest: Any) -> None:
    items = vocabulary_coverage(fake_corpus, small_manifest, source_type="human")
    assert {i.item for i in items} == {"yes", "no"}
    assert all(i.clips == 0 and i.speakers == 0 and not i.covered for i in items)
    synthetic = {i.item: i for i in vocabulary_coverage(fake_corpus, small_manifest, "synthetic")}
    assert synthetic["yes"].covered and synthetic["yes"].speakers >= 2
