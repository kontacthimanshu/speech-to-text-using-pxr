"""Feature sources for the four compared representations (research R2-012, task T066).

| Label | Input |
|---|---|
| ``primary:pxr`` | decoded PXR -> dB (``.pxr`` + sidecar); scored only through ``recognise()`` |
| ``ablation:quantized-float`` | float log-Mel -> PXR mapping -> uint8 -> dB, never serialised |
| ``baseline:float-logmel`` | float log-Mel dB (``.logmel.npy``) |
| ``baseline:waveform`` | normalised PCM framed 400/160, each frame RMS-normalised |

Every representation goes through the same endpointing, normalisation and matcher. Baselines are
labelled and never feed primary results: ``recognise()`` refuses them (type gate). For the noise
conditions (``white10db``, ``bg10db``) the test recording is mixed with seeded noise at 10 dB SNR
and the representation is recomputed from the noisy audio; for the primary path the noisy audio is
converted by the Phase 1 pipeline into a PXR, which ``recognise()`` then reads.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from pare.audio import load_wav_bytes, normalize
from pare.audio.encode import pcm16_wav_bytes
from pare.config.limits import Limits
from pare.corpus.augment import add_noise, derive_seed
from pare.corpus.pxr_store import CorpusPxr
from pare.corpus.records import CorpusSample
from pare.corpus.registry import CorpusStore
from pare.dictionary.format import LoadedDictionary
from pare.features import REFERENCE_CONFIG, AcousticFeatureConfig, log_mel_db
from pare.matching.base import PreparedDictionary, prepare_dictionary
from pare.matching.frontend import (
    DEFAULT_FRONTEND,
    FeatureMatrix,
    FrontendConfig,
    PreparedUtterance,
    find_span,
    prepare,
)
from pare.quantize import from_gray, to_gray

Representation = Literal[
    "primary:pxr", "ablation:quantized-float", "baseline:float-logmel", "baseline:waveform"
]
REPRESENTATIONS: tuple[Representation, ...] = (
    "primary:pxr",
    "ablation:quantized-float",
    "baseline:float-logmel",
    "baseline:waveform",
)
Condition = Literal["clean", "white10db", "bg10db"]
CONDITIONS: tuple[Condition, ...] = ("clean", "white10db", "bg10db")
SNR_DB = 10.0
NOISE_SEED = 0
FRAME, HOP, RATE = 400, 160, 16000


def check_representation(name: str) -> Representation:
    if name not in REPRESENTATIONS:
        from pare.errors import ConfigError

        raise ConfigError(
            "E-CONFIG-INVALID",
            "unknown representation",
            field="representation",
            found=name,
            required=list(REPRESENTATIONS),
        )
    return name


def waveform_frames(pcm: NDArray[np.floating]) -> NDArray[np.float64]:
    """``(T, 400)`` frames at hop 160 (same framing count as the reference STFT, no padding)."""
    x = np.asarray(pcm, dtype=np.float64)
    if x.size < FRAME:
        x = np.pad(x, (0, FRAME - x.size))
    n = 1 + (x.size - FRAME) // HOP
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(n)[:, None]
    out: NDArray[np.float64] = x[idx]
    return out


def waveform_utterance(
    pcm: NDArray[np.floating], frontend: FrontendConfig = DEFAULT_FRONTEND
) -> PreparedUtterance:
    """Endpoint on frame energy (dB) with the shared rule; each kept frame is RMS-normalised."""
    frames = waveform_frames(pcm)
    rms = np.sqrt(np.mean(frames * frames, axis=1))
    energy_db = 20.0 * np.log10(np.maximum(rms, 1e-5))  # -100 dB floor, as the log-Mel floor
    status, (start, end) = find_span(energy_db[None, :], frontend)
    kept = frames[start:end]
    norms = np.sqrt(np.mean(kept * kept, axis=1, keepdims=True))
    feats = kept / np.maximum(norms, 1e-12)
    return PreparedUtterance(
        features=feats.astype(np.float32),
        span=(start, end),
        frame_hop_s=HOP / RATE,
        status=status,
        flags=["baseline:waveform"],
        n_frames_total=int(frames.shape[0]),
    )


def logmel_utterance(
    db: NDArray[np.floating],
    *,
    quantized: bool,
    feature_config: AcousticFeatureConfig = REFERENCE_CONFIG,
    frontend: FrontendConfig = DEFAULT_FRONTEND,
) -> PreparedUtterance:
    hop = feature_config.hop_length / feature_config.sample_rate_hz
    values = np.asarray(db, dtype=np.float32)
    label = "baseline:float-logmel"
    if quantized:
        gray, _ = to_gray(values, feature_config.quantization)
        values = from_gray(gray, feature_config.quantization)
        label = "ablation:quantized-float"
    return prepare(FeatureMatrix(db=values, frame_hop_s=hop, representation=label), frontend)


def pcm_of(store: CorpusStore, sample: CorpusSample) -> NDArray[np.float64]:
    raw = load_wav_bytes(store.read_audio(sample.checksums["wav"]), Limits())
    return np.asarray(normalize(raw).samples, dtype=np.float64)


@dataclass
class NoiseBank:
    """Seeded noise sources for the SNR conditions; ``background`` are real-noise clips."""

    background: Sequence[NDArray[np.float64]] = ()

    def mix(
        self, pcm: NDArray[np.float64], condition: Condition, sample_id: str
    ) -> NDArray[np.float64]:
        seed = derive_seed(NOISE_SEED, f"{condition}:{sample_id}")
        if condition == "white10db":
            return add_noise(pcm, SNR_DB, seed)
        if condition == "bg10db":
            if not self.background:
                raise ValueError("bg10db needs real background-noise clips")
            clip = self.background[seed % len(self.background)]
            offset = (seed // 7) % max(1, clip.size)
            noise = np.roll(clip, -offset)
            return add_noise(pcm, SNR_DB, seed, noise=noise)
        return pcm

    @classmethod
    def from_store(cls, store: CorpusStore) -> NoiseBank:
        clips = [
            pcm_of(store, s)
            for s in sorted(store.samples(), key=lambda s: s.sample_id)
            if s.accepted and s.synthesis_settings.get("trial_source") == "real_noise"
        ]
        return cls(tuple(clips))


def noisy_wav(pcm: NDArray[np.float64]) -> bytes:
    peak = float(np.max(np.abs(pcm))) if pcm.size else 0.0
    scaled = pcm / peak * 0.99 if peak > 0.99 else pcm  # avoid clipping in PCM16
    return pcm16_wav_bytes(scaled, RATE)


class RepresentationSource:
    """Query and template features of one representation over a corpus store."""

    def __init__(
        self,
        representation: str,
        store: CorpusStore,
        *,
        feature_config: AcousticFeatureConfig = REFERENCE_CONFIG,
        frontend: FrontendConfig = DEFAULT_FRONTEND,
        noise: NoiseBank | None = None,
    ) -> None:
        self.representation = check_representation(representation)
        self.store = store
        self.pxr = CorpusPxr(store.data_root)
        self.feature_config = feature_config
        self.frontend = frontend
        self.noise = noise or NoiseBank()

    def _from_pcm(self, pcm: NDArray[np.float64]) -> PreparedUtterance:
        if self.representation == "baseline:waveform":
            return waveform_utterance(pcm, self.frontend)
        db = log_mel_db(pcm, self.feature_config).db
        return logmel_utterance(
            db,
            quantized=self.representation == "ablation:quantized-float",
            feature_config=self.feature_config,
            frontend=self.frontend,
        )

    def utterance(self, sample: CorpusSample, condition: Condition = "clean") -> PreparedUtterance:
        """Baseline query features (the primary path is scored through ``recognise()``)."""
        if self.representation == "primary:pxr":
            return prepare(self.pxr.read(sample, feature_config=self.feature_config), self.frontend)
        if condition == "clean" and self.representation != "baseline:waveform":
            db = np.load(self.pxr.npy_path(sample))
            return logmel_utterance(
                db,
                quantized=self.representation == "ablation:quantized-float",
                feature_config=self.feature_config,
                frontend=self.frontend,
            )
        pcm = pcm_of(self.store, sample)
        return self._from_pcm(self.noise.mix(pcm, condition, sample.sample_id))

    def noisy_wav_bytes(self, sample: CorpusSample, condition: Condition) -> bytes:
        pcm = pcm_of(self.store, sample)
        return noisy_wav(self.noise.mix(pcm, condition, sample.sample_id))

    def dictionary(self, loaded: LoadedDictionary) -> PreparedDictionary:
        """Templates of the same reference samples in this representation."""
        if self.representation == "primary:pxr":
            return prepare_dictionary(loaded, self.frontend)
        utterances = tuple(
            self.utterance(self.store.get_sample(entry.sample_id)) for entry in loaded.templates
        )
        return PreparedDictionary(loaded, self.frontend, utterances)


__all__ = [
    "CONDITIONS",
    "REPRESENTATIONS",
    "Condition",
    "NoiseBank",
    "Representation",
    "RepresentationSource",
    "logmel_utterance",
    "waveform_frames",
    "waveform_utterance",
]
