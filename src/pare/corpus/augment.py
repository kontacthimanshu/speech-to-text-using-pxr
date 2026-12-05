"""Gain and noise augmentation with seeds and lineage (FR-016 Phase 1 portion)."""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray

from pare.audio import load_wav_bytes, normalize
from pare.audio.encode import pcm16_wav_bytes
from pare.config.limits import Limits
from pare.corpus.quality import assess_wav
from pare.corpus.records import AugmentationLineage, AugmentationOp, CorpusSample
from pare.errors import ConfigError
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes

RATE_HZ = 16000


def apply_gain(x: NDArray[np.floating], gain_db: float) -> NDArray[np.float64]:
    out: NDArray[np.float64] = np.asarray(x, dtype=np.float64) * 10.0 ** (gain_db / 20.0)
    return out


def add_noise(
    x: NDArray[np.floating],
    snr_db: float,
    seed: int,
    source: str = "white",
    noise: NDArray[np.floating] | None = None,
) -> NDArray[np.float64]:
    """Add noise scaled so that ``10 log10(P_signal / P_noise) == snr_db`` exactly."""
    signal = np.asarray(x, dtype=np.float64)
    if noise is None:
        if source != "white":
            raise ConfigError(
                "E-CONFIG-INVALID",
                "unknown noise source",
                field="noise_source",
                found=source,
                required="white or a fixture array",
            )
        noise = np.random.default_rng(seed).standard_normal(signal.size)
    n = np.resize(np.asarray(noise, dtype=np.float64), signal.size)
    p_signal, p_noise = float(np.mean(signal**2)), float(np.mean(n**2))
    if p_signal == 0 or p_noise == 0:
        return signal.copy()
    noisy: NDArray[np.float64] = signal + n * np.sqrt(
        p_signal / (p_noise * 10.0 ** (snr_db / 10.0))
    )
    return noisy


def derive_seed(seed: int, sample_id: str) -> int:
    return int(sha256_bytes(f"{seed}:{sample_id}".encode()).removeprefix("sha256:")[:8], 16)


def augment_sample(
    sample: CorpusSample,
    store: Any,
    op: str,
    params: dict[str, float],
    *,
    seed: int,
    limits: Limits | None = None,
) -> CorpusSample:
    """Derive, quality-check and register an augmented sample (16 kHz PCM16)."""
    raw = load_wav_bytes(store.read_audio(sample.checksums["wav"]), limits or Limits())
    x = normalize(raw).samples
    if op == "gain":
        y = apply_gain(x, params["gain_db"])
    elif op == "noise":
        y = add_noise(x, params["snr_db"], seed)
    else:
        raise ConfigError(
            "E-CONFIG-INVALID",
            "unsupported augmentation",
            field="kind",
            found=op,
            required="gain | noise",
        )
    wav = pcm16_wav_bytes(y, RATE_HZ)
    quality = assess_wav(
        wav, limits, expected_duration_s=x.size / RATE_HZ, duration_tolerance_s=1.0 / RATE_HZ
    )
    lineage = sample.augmentation_lineage
    ops = [*lineage.ops, AugmentationOp(op=op, params=dict(params), seed=seed)]
    child_id = (
        "smp_"
        + sha256_bytes(
            canonical_json(
                {
                    "parent": sample.sample_id,
                    "op": op,
                    "params": params,
                    "seed": seed,
                }
            )
        ).removeprefix("sha256:")[:26]
    )
    child = CorpusSample.model_validate(
        {
            **sample.model_dump(),
            "sample_id": child_id,
            "source_type": "augmented",
            "seed": seed,
            "augmentation_lineage": AugmentationLineage(
                parent_sample_id=sample.sample_id, family_id=lineage.family_id, ops=ops
            ).model_dump(),
            "split": "unassigned",
            "duplicate_family_id": None,
            "quality_disposition": quality.disposition,
            "timings": [],
        }
    )
    registered: CorpusSample = store.register_audio(child, wav)
    return registered
