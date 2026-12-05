"""Acoustic PXR profile (acoustic-pxr-profile.md §1, §3): gray matrix <-> PXR1 + sidecar.

Cell ``(x, y)`` holds frame ``x`` and Mel band ``n_mels - 1 - y`` (row 0 = highest band). Only
:func:`read_acoustic_pxr` can construct a :class:`DecodedPxrMatrix`, the sole input type later
recognisers accept (FR-008, SC-071).
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import NDArray

from pare.errors import PxrRefused, SidecarRefused
from pare.features.config import AcousticFeatureConfig
from pare.features.logmel import TimingMap
from pare.provenance.hashing import sha256_bytes
from pare.provenance.store import write_bytes_atomic
from pare.pxr.native.decoder import decode_pxr
from pare.pxr.port import PxrCodec, PxrLimits
from pare.pxr.sidecar import (
    FRAME_CENTER_FORMULA,
    FRAME_START_FORMULA,
    PROFILE_ID,
    Sidecar,
    check_binding,
    check_feature_config,
    feature_config_record,
    parse_sidecar,
    sidecar_bytes,
)
from pare.quantize.gray import QuantizationStats

PathLike = str | os.PathLike[str]
SIDECAR_SUFFIX = ".meta.json"
_REPO = Path(__file__).resolve().parents[3]
_TOKEN = object()


@dataclass(frozen=True)
class Lineage:
    recording_id: str | None
    wav_sha256: str | None
    pcm16_sha256: str | None
    float_features_sha256: str | None
    pare_version: str
    git_revision: str | None
    env_fingerprint_id: str | None


@dataclass(frozen=True)
class SidecarInput:
    feature_config: AcousticFeatureConfig
    timing: TimingMap
    quantization: QuantizationStats
    lineage: Lineage


@dataclass(frozen=True)
class PXRArtifact:
    pxr_path: Path
    sidecar_path: Path
    pxr_sha256: str
    sidecar_sha256: str
    width: int
    height: int
    codec_backend: str
    codec_version: str
    reference_conformance: str


@dataclass(frozen=True)
class DecodedPxrMatrix:
    """Decoded acoustic matrix ``uint8[n_mels, n_frames]`` (row m = Mel band m) with timing."""

    gray: NDArray[np.uint8]
    timing: TimingMap
    sidecar: Sidecar
    pxr_sha256: str
    _token: object = field(repr=False, compare=False, kw_only=True)

    def __post_init__(self) -> None:
        if self._token is not _TOKEN:
            raise TypeError("DecodedPxrMatrix is created only by read_acoustic_pxr")


@dataclass(frozen=True)
class TimingUnknownMatrix:
    """A PXR decoded without its sidecar (S-05): not eligible as recognition input."""

    gray: NDArray[np.uint8]
    pxr_sha256: str
    timing_unknown: bool = True


def sidecar_path_for(pxr: Path) -> Path:
    return pxr.with_name(pxr.name + SIDECAR_SUFFIX)


@lru_cache(maxsize=1)
def native_conformance() -> str:
    """``verified`` when the differential evidence passed, else ``unverified``/``blocked``."""
    evidence = _REPO / "artifacts" / "codec" / "differential.jsonl"
    if evidence.is_file():
        rows = [json.loads(x) for x in evidence.read_text(encoding="utf-8").splitlines() if x]
        keys = ("encode_byte_identical", "reference_decode_exact", "native_decode_exact")
        if len(rows) >= 1010 and all(all(r.get(k) for k in keys) for r in rows):
            return "verified"
    golden = _REPO / "fixtures" / "pxr-golden" / "provenance.json"
    return "unverified" if golden.is_file() else "blocked"


def gray_to_rgb(gray: NDArray[np.uint8]) -> NDArray[np.uint8]:
    """Flip so row 0 is the highest band and expand to R = G = B."""
    return np.ascontiguousarray(np.repeat(gray[::-1, :, None], 3, axis=2))


def build_sidecar(
    pxr_bytes: bytes, gray: NDArray[np.uint8], meta: SidecarInput, codec: PxrCodec
) -> Sidecar:
    cfg = meta.feature_config
    conformance = "verified" if codec.name == "reference" else native_conformance()
    raw: dict[str, Any] = {
        "schema_version": 1,
        "profile": PROFILE_ID,
        "pxr": {
            "sha256": sha256_bytes(pxr_bytes),
            "grammar": "PXR1",
            "pixel_format": "RGB",
            "width": int(gray.shape[1]),
            "height": int(gray.shape[0]),
            "codec_backend": codec.name,
            "codec_version": codec.version,
            "reference_conformance": conformance,
        },
        "axes": {
            "rows": "mel_band_descending",
            "columns": "time_frame_ascending",
            "row0_mel_index": cfg.n_mels - 1,
        },
        "feature_config": feature_config_record(cfg),
        "mapping": cfg.quantization.model_dump(mode="json"),
        "timing": {
            "sample_rate_hz": meta.timing.sample_rate_hz,
            "hop_length": meta.timing.hop_length,
            "win_length": meta.timing.win_length,
            "n_frames": meta.timing.n_frames,
            "time_origin_s": str(meta.timing.time_origin_s),
            "frame_start_formula": FRAME_START_FORMULA,
            "frame_center_formula": FRAME_CENTER_FORMULA,
            "original_duration_s": f"{meta.timing.original_duration_s:.6f}",
            "padded_samples_at_end": meta.timing.padded_samples_at_end,
        },
        "quantization": asdict(meta.quantization),
        "lineage": asdict(meta.lineage),
    }
    return Sidecar.model_validate(raw)


def _check_gray(gray: NDArray[np.uint8], cfg: AcousticFeatureConfig) -> None:
    if gray.dtype != np.uint8 or gray.ndim != 2:
        raise PxrRefused(
            "E-PXR-ENCODE",
            "acoustic matrix must be uint8[n_mels, n_frames]",
            field="gray",
            found=f"{gray.dtype}{gray.shape}",
            required="uint8[n_mels, n_frames]",
        )
    if gray.shape[0] != cfg.n_mels or not 1 <= gray.shape[1] <= 4096:
        raise PxrRefused(
            "E-PXR-DIMENSION",
            "matrix dimensions violate the acoustic profile",
            field="gray.shape",
            found=f"{gray.shape[0]}x{gray.shape[1]}",
            required=f"{cfg.n_mels} x 1..4096",
        )


def encode_acoustic(
    gray: NDArray[np.uint8], meta: SidecarInput, codec: PxrCodec
) -> tuple[bytes, Sidecar]:
    """Encode the matrix and build its sidecar (no verification, no I/O)."""
    _check_gray(gray, meta.feature_config)
    document = codec.encode(gray_to_rgb(gray), profile="readable")
    return document, build_sidecar(document, gray, meta, codec)


def decode_acoustic_document(
    data: bytes, limits: PxrLimits, *, n_mels: int = 80, codec: PxrCodec | None = None
) -> NDArray[np.uint8]:
    """Decode and enforce A-01..A-04; returns ``uint8[n_mels, n_frames]`` (row m = band m)."""
    rgb = codec.decode(data, limits=limits) if codec is not None else decode_pxr(data, limits)
    if rgb.shape[2] != 3:
        raise PxrRefused(
            "E-PXR-NOT-GRAY",
            "acoustic documents are RGB without alpha (A-01)",
            field="pixel_format",
            found="RGBA",
            required="RGB",
        )
    if rgb.shape[0] != n_mels:
        raise PxrRefused(
            "E-PXR-DIMENSION",
            "height must equal n_mels (A-03)",
            field="height",
            found=rgb.shape[0],
            required=n_mels,
        )
    gray_equal = (rgb[:, :, 0] == rgb[:, :, 1]) & (rgb[:, :, 1] == rgb[:, :, 2])
    if not gray_equal.all():
        y, x = (int(v) for v in np.argwhere(~gray_equal)[0])
        raise PxrRefused(
            "E-PXR-NOT-GRAY",
            f"pixel ({x},{y}) has R, G, B not all equal (A-02)",
            field="pixel",
            found=rgb[y, x].tolist(),
            required="R = G = B",
        )
    return np.ascontiguousarray(rgb[::-1, :, 0])


def write_acoustic_pxr(
    gray: NDArray[np.uint8],
    meta: SidecarInput,
    out: PathLike,
    codec: PxrCodec,
    *,
    force: bool = False,
) -> PXRArtifact:
    """Encode, verify by decoding, then write ``out`` and ``out.meta.json`` atomically."""
    document, sidecar = encode_acoustic(gray, meta, codec)
    decoded = decode_acoustic_document(
        document, PxrLimits(), n_mels=meta.feature_config.n_mels, codec=codec
    )
    if not np.array_equal(decoded, gray):
        from pare.errors import VerificationError

        raise VerificationError("E-VERIFY-MISMATCH", "document does not decode to the matrix")
    pxr_path = Path(out)
    side_path = sidecar_path_for(pxr_path)
    side = sidecar_bytes(sidecar)
    write_bytes_atomic(pxr_path, document, force=force)
    write_bytes_atomic(side_path, side, force=force)
    return artifact_for(pxr_path, side_path, document, side, sidecar)


def artifact_for(
    pxr_path: Path, side_path: Path, document: bytes, side: bytes, sidecar: Sidecar
) -> PXRArtifact:
    return PXRArtifact(
        pxr_path,
        side_path,
        sha256_bytes(document),
        sha256_bytes(side),
        sidecar.pxr.width,
        sidecar.pxr.height,
        sidecar.pxr.codec_backend,
        sidecar.pxr.codec_version,
        sidecar.pxr.reference_conformance,
    )


def timing_from(sidecar: Sidecar) -> TimingMap:
    t = sidecar.timing
    return TimingMap(
        t.sample_rate_hz,
        t.hop_length,
        t.win_length,
        t.n_frames,
        Decimal(t.original_duration_s),
        t.padded_samples_at_end,
        Decimal(t.time_origin_s),
    )


def read_acoustic_pxr(
    pxr: PathLike,
    sidecar: PathLike | None,
    limits: PxrLimits,
    *,
    feature_config: AcousticFeatureConfig | None = None,
    codec: PxrCodec | None = None,
) -> DecodedPxrMatrix | TimingUnknownMatrix:
    """Read only ``pxr`` and ``sidecar``; without a sidecar the result is ``timing_unknown``."""
    document = Path(pxr).read_bytes()
    if sidecar is None:
        gray = decode_acoustic_document(document, limits, codec=codec)
        return TimingUnknownMatrix(gray, sha256_bytes(document))
    side_path = Path(sidecar)
    if not side_path.is_file():
        raise SidecarRefused(
            "E-SIDECAR-MISSING",
            "sidecar not found",
            field="sidecar",
            found=side_path.name,
            required="<stem>.pxr.meta.json",
        )
    parsed = parse_sidecar(side_path.read_bytes())
    gray = decode_acoustic_document(document, limits, n_mels=parsed.n_mels, codec=codec)
    check_binding(parsed, document, width=gray.shape[1], height=gray.shape[0])
    if feature_config is not None:
        check_feature_config(parsed, feature_config)
    return DecodedPxrMatrix(gray, timing_from(parsed), parsed, parsed.pxr.sha256, _token=_TOKEN)
