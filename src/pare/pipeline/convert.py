"""WAV -> PXR conversion with verify-before-publish (FR-001..FR-009, data-model §7).

validate -> normalise -> store originals -> features -> quantize -> encode -> decode-verify ->
atomic publish of ``.pxr``, sidecar and ``.logmel.npy`` -> retention. Run-specific values
(conversion id, timings, memory) live only in the :class:`ConversionRecord`, never in the three
published files, so repeated conversions are byte-identical (SC-105).
"""

from __future__ import annotations

import io
import os
import secrets
import sys
import time
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import psutil

from pare import __version__
from pare.audio import load_wav, normalize
from pare.config.schemas import ProjectConfig
from pare.errors import ConfigError, PareError, VerificationError
from pare.features import REFERENCE_CONFIG, AcousticFeatureConfig, load_feature_config
from pare.features.logmel import FloatLogMel, TimingMap, _bank
from pare.features.stft import frame_count, stft_power
from pare.pipeline.cancel import CancelToken
from pare.provenance.env import environment_fingerprint
from pare.provenance.git import git_revision
from pare.provenance.hashing import sha256_bytes
from pare.provenance.retention import (
    RetentionPolicy,
    apply_retention,
    refuse_if_deleted,
    store_originals,
)
from pare.provenance.store import ContentStore, write_bytes_atomic
from pare.pxr.acoustic import (
    Lineage,
    SidecarInput,
    decode_acoustic_document,
    encode_acoustic,
    sidecar_path_for,
)
from pare.pxr.port import PxrLimits, get_codec
from pare.pxr.sidecar import check_binding, parse_sidecar, sidecar_bytes
from pare.quantize import QuantizationStats, to_gray

PathLike = str | os.PathLike[str]


@dataclass
class ConversionRecord:
    """Provenance of one conversion run (data-model §7)."""

    conversion_id: str
    source_name: str
    status: str = "pending"
    state_history: list[str] = field(default_factory=lambda: ["pending"])
    refusal: dict[str, Any] | None = None
    recording_id: str | None = None
    wav_sha256: str | None = None
    pcm16_sha256: str | None = None
    feature_config_id: str | None = None
    config_sha256: str | None = None
    pxr_sha256: str | None = None
    sidecar_sha256: str | None = None
    float_npy_sha256: str | None = None
    pxr_path: str | None = None
    sidecar_path: str | None = None
    npy_path: str | None = None
    codec_backend: str | None = None
    reference_conformance: str | None = None
    n_frames: int | None = None
    original_duration_s: str | None = None
    normalization_rules: dict[str, Any] = field(default_factory=dict)
    quality_flags: list[str] = field(default_factory=list)
    quantization: QuantizationStats | None = None
    saturated_samples: int | None = None
    retention_policy: str = RetentionPolicy.RETAIN.value
    retention: str | None = None
    pare_version: str = __version__
    git_revision: str | None = None
    env_fingerprint_id: str | None = None
    timings_ms: dict[str, float] = field(default_factory=dict)
    peak_rss_bytes: int = 0

    def advance(self, state: str) -> None:
        self.status = state
        self.state_history.append(state)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def new_id(prefix: str) -> str:
    return f"{prefix}_{int(time.time() * 1000):013x}{secrets.token_hex(6)}"


def peak_rss_bytes() -> int:
    info = psutil.Process().memory_info()
    peak = getattr(info, "peak_wset", None)
    if peak:
        return int(peak)
    if sys.platform != "win32":
        import resource

        scale = 1 if sys.platform == "darwin" else 1024
        return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * scale
    return int(info.rss)


@lru_cache(maxsize=4)
def _env_id(root: Path) -> str:
    return environment_fingerprint(root).env_id


def _repo_root(cfg: ProjectConfig) -> Path:
    return cfg.base_dir or Path.cwd()


def output_paths(wav: Path, out_dir: Path) -> tuple[Path, Path, Path]:
    stem = wav.stem
    pxr = out_dir / f"{stem}.pxr"
    return pxr, sidecar_path_for(pxr), out_dir / f"{stem}.logmel.npy"


def _npy_bytes(db: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    np.save(buffer, db.astype(np.float32), allow_pickle=False)
    return buffer.getvalue()


class _Timer:
    def __init__(self, record: ConversionRecord) -> None:
        self.record = record

    def __call__(self, key: str, start: float) -> None:
        self.record.timings_ms[key] = round((time.perf_counter() - start) * 1000.0, 3)


def convert(
    wav: PathLike,
    out_dir: PathLike,
    cfg: ProjectConfig,
    *,
    feature_config: AcousticFeatureConfig | str | None = None,
    retention: str | None = None,
    force: bool = False,
    backend: str | None = None,
    cancel: CancelToken | None = None,
) -> ConversionRecord:
    """Convert one WAV; raises a :class:`PareError` (with ``.record``) on refusal or failure."""
    source = Path(wav)
    record = ConversionRecord(new_id("cnv"), source.name)
    record.retention_policy = RetentionPolicy(retention or cfg.retention.default_policy).value
    timer = _Timer(record)
    try:
        return _run(
            source, Path(out_dir), cfg, record, timer, feature_config, force, backend, cancel
        )
    except PareError as exc:
        if record.status not in ("failed", "refused"):
            record.advance("failed" if isinstance(exc, VerificationError) else "refused")
        record.refusal = exc.to_dict()
        exc.record = record  # type: ignore[attr-defined]
        raise
    finally:
        record.peak_rss_bytes = peak_rss_bytes()


def _run(
    source: Path,
    out_dir: Path,
    cfg: ProjectConfig,
    record: ConversionRecord,
    timer: _Timer,
    feature_config: AcousticFeatureConfig | str | None,
    force: bool,
    backend: str | None,
    cancel: CancelToken | None,
) -> ConversionRecord:
    if isinstance(feature_config, str):
        fcfg = load_feature_config(feature_config)
    else:
        fcfg = feature_config or (
            REFERENCE_CONFIG
            if cfg.features.config_id == REFERENCE_CONFIG.config_id
            else load_feature_config(cfg.features.config_id)
        )
    record.feature_config_id, record.config_sha256 = fcfg.config_id, fcfg.sha256
    pxr_path, side_path, npy_path = output_paths(source, out_dir)
    record.advance("validating")
    if not force:
        for path in (pxr_path, side_path, npy_path):
            if path.exists():
                raise ConfigError(
                    "E-OUTPUT-EXISTS",
                    "output exists; use --force",
                    field="out_dir",
                    found=path.name,
                    required="absent or --force",
                )
    store = ContentStore(cfg.paths.data_root)
    start = time.perf_counter()
    raw = load_wav(source, cfg.limits)
    timer("decode", start)
    refuse_if_deleted(raw.wav_sha256, store)
    record.wav_sha256 = raw.wav_sha256
    record.recording_id = "rec_" + raw.wav_sha256.removeprefix("sha256:")[:26]

    record.advance("normalising")
    start = time.perf_counter()
    norm = normalize(raw)
    timer("normalise", start)
    record.pcm16_sha256 = norm.pcm16_sha256
    record.normalization_rules = dict(norm.rules)
    record.quality_flags = sorted(norm.quality_flags)
    record.saturated_samples = norm.saturated_samples
    record.original_duration_s = f"{norm.original_duration_s:.6f}"
    store_originals(raw, norm, store)
    if cancel is not None:
        cancel.raise_if_cancelled()

    record.advance("extracting")
    start = time.perf_counter()
    power = stft_power(norm.samples, fcfg)
    timer("stft", start)
    start = time.perf_counter()
    db = 10.0 * np.log10(np.maximum(_bank(fcfg) @ power.T, fcfg.log_floor_power))
    frames, padded = frame_count(norm.samples.size, fcfg)
    timing = TimingMap(
        fcfg.sample_rate_hz,
        fcfg.hop_length,
        fcfg.win_length,
        frames,
        norm.original_duration_s,
        padded,
    )
    logmel = FloatLogMel(np.ascontiguousarray(db), timing, fcfg.config_id)
    timer("mel", start)
    npy = _npy_bytes(logmel.db)
    record.float_npy_sha256 = sha256_bytes(npy)
    record.n_frames = frames

    record.advance("quantizing")
    start = time.perf_counter()
    gray, stats = to_gray(logmel, fcfg.quantization)
    timer("quantize", start)
    record.quantization = stats

    record.advance("encoding")
    root = _repo_root(cfg)
    record.git_revision = git_revision(root)
    record.env_fingerprint_id = _env_id(root)
    lineage = Lineage(
        record.recording_id,
        raw.wav_sha256,
        norm.pcm16_sha256,
        record.float_npy_sha256,
        __version__,
        record.git_revision,
        record.env_fingerprint_id,
    )
    codec = get_codec(backend or cfg.pxr.backend)  # type: ignore[arg-type]
    start = time.perf_counter()
    document, sidecar = encode_acoustic(gray, SidecarInput(fcfg, timing, stats, lineage), codec)
    side = sidecar_bytes(sidecar)
    timer("encode", start)
    record.codec_backend = codec.name
    record.reference_conformance = sidecar.pxr.reference_conformance

    record.advance("verifying")
    start = time.perf_counter()
    decoded = decode_acoustic_document(
        document,
        PxrLimits(cfg.limits.pxr_max_dimension, cfg.limits.pxr_max_bytes),
        n_mels=fcfg.n_mels,
        codec=codec,
    )
    reparsed = parse_sidecar(side)
    if not np.array_equal(decoded, gray) or reparsed != sidecar:
        diff = int(np.sum(decoded != gray)) if decoded.shape == gray.shape else -1
        raise VerificationError(
            "E-VERIFY-MISMATCH",
            "round-trip verification found a difference",
            field="pxr",
            found=f"{diff} differing cells",
            required="0 differences",
        )
    check_binding(reparsed, document, width=gray.shape[1], height=gray.shape[0])
    timer("verify", start)

    out_dir.mkdir(parents=True, exist_ok=True)
    write_bytes_atomic(npy_path, npy, force=force)
    write_bytes_atomic(pxr_path, document, force=force)
    write_bytes_atomic(side_path, side, force=force)
    record.pxr_sha256 = sidecar.pxr.sha256
    record.sidecar_sha256 = sha256_bytes(side)
    record.pxr_path, record.sidecar_path, record.npy_path = (
        str(pxr_path),
        str(side_path),
        str(npy_path),
    )
    record.advance("succeeded")
    apply_retention(record, store)
    return record
