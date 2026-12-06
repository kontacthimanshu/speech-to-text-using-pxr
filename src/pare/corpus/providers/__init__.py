"""Synthesis providers behind the provider-neutral port (research R-008)."""

from __future__ import annotations

from typing import Any

from pare.corpus.providers.base import (
    PermanentProviderError,
    ProviderCapabilities,
    QuotaExceeded,
    SynthesisProvider,
    SynthesisRequest,
    SynthesisResult,
    TransientProviderError,
)
from pare.corpus.providers.cached import CachedProvider, store_in_cache
from pare.corpus.providers.espeak_ng import EspeakNgProvider
from pare.corpus.providers.fake import FakeProvider
from pare.corpus.providers.noise import NoiseProvider
from pare.corpus.providers.piper import PiperProvider
from pare.errors import ConfigError

PROVIDERS = ("piper", "espeak-ng", "fake", "noise", "cached")


def get_provider(name: str, **options: Any) -> SynthesisProvider:
    if name == "piper":
        return PiperProvider(**options)
    if name == "espeak-ng":
        return EspeakNgProvider(**options)
    if name == "fake":
        return FakeProvider(**options)
    if name == "noise":
        return NoiseProvider(**options)
    if name == "cached":
        return CachedProvider(**options)
    raise ConfigError(
        "E-ARGS", "unknown provider", field="--provider", found=name, required=" | ".join(PROVIDERS)
    )


__all__ = [
    "PROVIDERS",
    "CachedProvider",
    "EspeakNgProvider",
    "FakeProvider",
    "NoiseProvider",
    "PermanentProviderError",
    "PiperProvider",
    "ProviderCapabilities",
    "QuotaExceeded",
    "SynthesisProvider",
    "SynthesisRequest",
    "SynthesisResult",
    "TransientProviderError",
    "get_provider",
    "store_in_cache",
]
