"""Replay synthesis assets by request hash; never synthesises (research R-008, NFR-001)."""

from __future__ import annotations

import json
from pathlib import Path

from pare.corpus.providers.base import (
    PermanentProviderError,
    ProviderCapabilities,
    SynthesisRequest,
    SynthesisResult,
)
from pare.corpus.voices import VoiceProfile, load_voices
from pare.provenance.canonical_json import canonical_json
from pare.provenance.hashing import sha256_bytes
from pare.provenance.store import write_bytes_atomic


def _paths(cache_root: Path, request_sha256: str) -> tuple[Path, Path]:
    hex_ = request_sha256.removeprefix("sha256:")
    folder = Path(cache_root) / "tts" / hex_[:2]
    return folder / f"{hex_}.wav", folder / f"{hex_}.json"


def store_in_cache(cache_root: Path, req: SynthesisRequest, result: SynthesisResult) -> Path:
    """Store a synthesis result under its request hash (idempotent)."""
    wav_path, meta_path = _paths(cache_root, req.sha256)
    meta = {
        "request": req.to_dict(),
        "request_sha256": req.sha256,
        "provider_id": result.provider_id,
        "provider_model": result.provider_model,
        "engine_version": result.engine_version,
        "engine_args": result.engine_args,
        "unsupported": list(result.unsupported),
        "wav_sha256": sha256_bytes(result.wav_bytes),
    }
    write_bytes_atomic(wav_path, result.wav_bytes, force=True)
    write_bytes_atomic(meta_path, canonical_json(meta), force=True)
    return wav_path


class CachedProvider:
    provider_id = "cached"

    def __init__(self, cache_root: Path | str) -> None:
        self.cache_root = Path(cache_root)

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(self.provider_id)

    def list_voices(self) -> list[VoiceProfile]:
        cached = {
            json.loads(p.read_text(encoding="utf-8"))["request"]["voice_id"]
            for p in (self.cache_root / "tts").glob("*/*.json")
        }
        return [v for k, v in load_voices().items() if k in cached]

    def synthesize(self, req: SynthesisRequest, *, timeout_s: float) -> SynthesisResult:
        wav_path, meta_path = _paths(self.cache_root, req.sha256)
        if not meta_path.is_file():
            raise PermanentProviderError(
                "E-CACHE-MISS",
                "request not in cache",
                field="request",
                found=req.sha256,
                required="cached asset",
            )
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        data = wav_path.read_bytes() if wav_path.is_file() else b""
        if sha256_bytes(data) != meta["wav_sha256"]:
            raise PermanentProviderError(
                "E-CACHE-HASH",
                "cached asset failed hash verification",
                field="cache",
                found=wav_path.name,
                required=meta["wav_sha256"],
            )
        return SynthesisResult(
            data,
            meta["provider_id"],
            meta["provider_model"],
            meta["engine_version"],
            list(meta["engine_args"]),
            tuple(meta.get("unsupported", [])),
        )
