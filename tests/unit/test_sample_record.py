"""T084 - FR-017 sample records, timing provenance and canonical serialisation."""

from __future__ import annotations

import json
from typing import Any

import pytest

from pare.corpus.records import (
    Annotation,
    CorpusSample,
    Timing,
    check_timings,
    sample_bytes,
    with_provider_alignment,
)
from pare.errors import CorpusRefused

FR017 = [
    "sample_id",
    "recording_id",
    "intended_text",
    "normalized_text",
    "pronunciation_variants",
    "voice_id",
    "identity_group",
    "provider",
    "provider_model",
    "provider_version",
    "synthesis_settings",
    "source_type",
    "language",
    "accent",
    "augmentation_lineage",
    "audio_params",
    "checksums",
    "rights_ref",
    "split",
    "duplicate_family_id",
    "quality_disposition",
    "timings",
]


def test_accepted_samples_require_fr017_fields(make_sample: Any) -> None:
    sample = make_sample("smp_x", "yes", "g")
    data = sample.model_dump()
    for name in [*FR017, "expected_phones", "seed"]:
        assert name in data
    for required in ("provider_version", "rights_ref", "recording_id"):
        broken = dict(data, **{required: None})
        with pytest.raises(CorpusRefused) as info:
            CorpusSample.model_validate(broken)
        assert info.value.code == "E-CORPUS-RECORD"
    # quarantined samples may lack evidence fields
    CorpusSample.model_validate(
        dict(data, provider_version=None, quality_disposition="quarantined:silent")
    )


def test_timing_provenance_enum(make_sample: Any) -> None:
    with pytest.raises(CorpusRefused):
        Timing.model_validate({"unit": "Y", "start_s": 0.0, "end_s": 0.1, "provenance": "guess"})


def test_human_verified_requires_passed_audit(make_sample: Any) -> None:
    sample = make_sample("smp_x", "yes", "g")
    verified = sample.model_copy(
        update={"timings": [Timing(unit="Y", start_s=0.0, end_s=0.1, provenance="human_verified")]}
    )
    with pytest.raises(CorpusRefused) as info:
        check_timings(verified, [])
    assert info.value.code == "E-CORPUS-TIMING-UNVERIFIED"
    unaudited = Annotation(
        annotation_id="a1",
        sample_id="smp_x",
        spans=[],
        provenance_class="human",
        reviewer="r1",
        audit_status="unaudited",
    )
    with pytest.raises(CorpusRefused):
        check_timings(verified, [unaudited])
    passed = unaudited.model_copy(update={"audit_status": "passed"})
    check_timings(verified, [passed])


def test_provider_alignment_never_overwrites_intended_labels(make_sample: Any) -> None:
    sample = make_sample("smp_x", "yes", "g")
    aligned = with_provider_alignment(
        sample, [("Y", 0.0, 0.05), ("EH", 0.05, 0.2), ("Z", 0.2, 0.3)]
    )
    assert aligned.expected_phones == sample.expected_phones == ["Y", "EH", "S"]
    assert aligned.intended_text == "yes"
    assert {t.provenance for t in aligned.timings} == {"provider_estimate"}


def test_canonical_json(make_sample: Any) -> None:
    sample = make_sample("smp_x", "yes", "g")
    data = sample_bytes(sample)
    assert data == sample_bytes(CorpusSample.model_validate(json.loads(data)))
    assert data.endswith(b"\n") and b"\r" not in data
