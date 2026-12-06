"""Real background noise cut into 1 s non-speech segments (research R2-009, data-model §2).

Each source file is cut into non-overlapping segments from its start. The first third of a file's
segments (rounded down) goes to validation and the rest to test, so validation and test never share
audio. Segment ids are derived from the source hash and the segment index, so a re-run gives the
same samples. Each segment is a separate recording (``recording_id`` names the source and span).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np

from pare.audio import load_wav_bytes, normalize
from pare.audio.encode import pcm16_wav_bytes
from pare.config.limits import Limits
from pare.corpus.records import AugmentationLineage, CorpusSample
from pare.corpus.registry import CorpusStore
from pare.corpus.rights import RightsRecord
from pare.corpus.textnorm import normalize_text
from pare.provenance.hashing import sha256_bytes

RATE = 16000


@dataclass(frozen=True)
class NonSpeechSegment:
    source_file_sha256: str
    source_name: str
    index: int
    start_s: float
    end_s: float
    category: Literal["real_noise", "silence", "synthetic_noise"]
    role: Literal["validation", "test"]

    @property
    def sample_id(self) -> str:
        key = f"{self.source_file_sha256}|{self.index}|{self.start_s}|{self.end_s}"
        return "smp_" + sha256_bytes(key.encode()).removeprefix("sha256:")[:26]


def plan_segments(
    source_sha: str,
    source_name: str,
    duration_s: float,
    *,
    segment_s: float = 1.0,
    category: Literal["real_noise", "silence", "synthetic_noise"] = "real_noise",
) -> list[NonSpeechSegment]:
    n = int(duration_s // segment_s)
    n_validation = n // 3
    return [
        NonSpeechSegment(
            source_sha,
            source_name,
            k,
            round(k * segment_s, 6),
            round((k + 1) * segment_s, 6),
            category,
            "validation" if k < n_validation else "test",
        )
        for k in range(n)
    ]


def segment_file(
    path: Path,
    store: CorpusStore,
    rights: RightsRecord,
    *,
    segment_s: float = 1.0,
    limits: Limits | None = None,
) -> list[CorpusSample]:
    """Register every segment of one noise file as a ``non_speech`` sample (idempotent)."""
    data = path.read_bytes()
    source_sha = sha256_bytes(data)
    audio = normalize(load_wav_bytes(data, limits or Limits(max_duration_s=3600.0)))
    samples = np.asarray(audio.samples, dtype=np.float64)
    name = path.stem
    store.put_rights(rights)
    out = []
    for seg in plan_segments(source_sha, name, samples.size / RATE, segment_s=segment_s):
        a, b = round(seg.start_s * RATE), round(seg.end_s * RATE)
        sample = _sample(seg, rights)
        if store.has_sample(seg.sample_id):
            out.append(store.get_sample(seg.sample_id))
            continue
        out.append(store.register_audio(sample, pcm16_wav_bytes(samples[a:b], RATE)))
    return out


def _sample(seg: NonSpeechSegment, rights: RightsRecord) -> CorpusSample:
    group = f"real-noise-{normalize_text(seg.source_name).replace(' ', '-')}"
    settings: dict[str, Any] = {
        "grid_role": seg.role,
        "trial_source": "real_noise",
        "noise_segment": {
            "source_file_sha256": seg.source_file_sha256,
            "source_name": seg.source_name,
            "index": seg.index,
            "start_s": seg.start_s,
            "end_s": seg.end_s,
            "category": seg.category,
        },
    }
    return CorpusSample.model_construct(
        schema_version=1,
        sample_id=seg.sample_id,
        recording_id=f"{seg.source_file_sha256}#{seg.start_s}-{seg.end_s}",
        intended_text=seg.source_name,
        normalized_text=normalize_text(seg.source_name),
        expected_phones=None,
        pronunciation_variants=[],
        voice_id=f"noise:{group}",
        identity_group=group,
        provider="real_noise",
        provider_model=rights.rights_id,
        provider_version="n/a",
        synthesis_settings=settings,
        seed=None,
        source_type="human",
        language="none",
        accent="none",
        augmentation_lineage=AugmentationLineage(
            parent_sample_id=None, family_id=f"fam_{seg.sample_id[4:]}"
        ),
        audio_params={},
        checksums={},
        rights_ref=rights.rights_id,
        split="unassigned",
        duplicate_family_id=None,
        quality_disposition="accepted",
        timings=[],
        target_id=f"ns-{normalize_text(seg.source_name).replace(' ', '-')}",
        target_kind="non_speech",
        context_type="bare",
        selection_status=None,
    )
