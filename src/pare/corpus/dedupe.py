"""Exact and near-duplicate families (FR-012, FR-018, research R-011).

Exact tier: identical canonical PCM16 hash. Near tier: frame-wise mean absolute difference of
float log-Mel dB (clipped to the mapping range) below ``threshold_db`` when frame counts differ by
at most two. Candidate pairs share normalised text and identity group, so cost stays per bucket.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from numpy.typing import NDArray

from pare.audio import load_wav_bytes, normalize
from pare.config.limits import Limits
from pare.corpus._unionfind import UnionFind
from pare.corpus.records import CorpusSample
from pare.corpus.registry import CorpusStore
from pare.features import REFERENCE_CONFIG, log_mel_db
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes

MAX_FRAME_DIFF = 2


@dataclass
class DuplicateFamily:
    family_id: str
    members: list[str]
    tiers: set[str] = field(default_factory=set)
    threshold_db: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "family_id": self.family_id,
            "members": self.members,
            "tiers": sorted(self.tiers),
            "threshold_db": self.threshold_db,
        }


def _logmel(store: CorpusStore, sample: CorpusSample) -> NDArray[np.float64]:
    raw = load_wav_bytes(store.read_audio(sample.checksums["wav"]), Limits())
    db = log_mel_db(normalize(raw).samples, REFERENCE_CONFIG).db
    mapping = REFERENCE_CONFIG.quantization
    return np.clip(db, mapping.db_min, mapping.db_max)


def mean_abs_db(a: NDArray[np.float64], b: NDArray[np.float64]) -> float | None:
    if abs(a.shape[1] - b.shape[1]) > MAX_FRAME_DIFF:
        return None
    t = min(a.shape[1], b.shape[1])
    return float(np.mean(np.abs(a[:, :t] - b[:, :t])))


def find_duplicates(store: CorpusStore, threshold_db: float = 1.0) -> list[DuplicateFamily]:
    """Group duplicates, record ``duplicate_family_id`` on members and persist the families."""
    samples = [s for s in store.samples() if s.accepted]
    buckets: dict[tuple[str, str], list[CorpusSample]] = {}
    for s in samples:
        buckets.setdefault((s.normalized_text, s.identity_group or ""), []).append(s)
    uf = UnionFind()
    tiers: dict[str, set[str]] = {}
    for bucket in buckets.values():
        if len(bucket) < 2:
            continue
        cache: dict[str, NDArray[np.float64]] = {}
        for i, a in enumerate(bucket):
            for b in bucket[i + 1 :]:
                if a.checksums["pcm16"] == b.checksums["pcm16"]:
                    tier = "exact"
                else:
                    if a.sample_id not in cache:
                        cache[a.sample_id] = _logmel(store, a)
                    if b.sample_id not in cache:
                        cache[b.sample_id] = _logmel(store, b)
                    diff = mean_abs_db(cache[a.sample_id], cache[b.sample_id])
                    if diff is None or diff >= threshold_db:
                        continue
                    tier = "near"
                uf.union(a.sample_id, b.sample_id)
                tiers.setdefault(a.sample_id, set()).add(tier)
                tiers.setdefault(b.sample_id, set()).add(tier)
    families: list[DuplicateFamily] = []
    member_of: dict[str, str] = {}
    for members in uf.groups().values():
        if len(members) < 2:
            continue
        fid = "dup_" + sha256_bytes(canonical_json(members)).removeprefix("sha256:")[:16]
        found = set().union(*(tiers.get(m, set()) for m in members))
        families.append(DuplicateFamily(fid, members, found, threshold_db))
        member_of.update(dict.fromkeys(members, fid))
    for s in samples:
        wanted = member_of.get(s.sample_id)
        if s.duplicate_family_id != wanted:
            store.put_sample(s.model_copy(update={"duplicate_family_id": wanted}))
    store.put_families(
        {
            "threshold_db": threshold_db,
            "max_frame_diff": MAX_FRAME_DIFF,
            "families": [f.to_dict() for f in families],
        }
    )
    return families


def independent_count(samples: Iterable[CorpusSample]) -> int:
    """Independent realisations: one per duplicate family, plus every singleton (FR-012)."""
    return len({s.family_key for s in samples if s.accepted})
