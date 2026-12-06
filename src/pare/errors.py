"""Error hierarchy and structured refusals (contracts/cli.md §3-§4, acoustic-pxr-profile.md §4).

Every failure PARE reports deliberately is a :class:`PareError` carrying a registered refusal code
plus ``field``/``found``/``required`` so a caller (or the CLI's ``--json`` mode) can say exactly
what was wrong without parsing prose. The class decides the process exit code.
"""

from __future__ import annotations

from typing import Any, ClassVar

#: Every refusal code PARE may emit, with a one-line meaning. Codes named in the contracts must be
#: registered here (tests/unit/test_errors.py checks the contracts against this table).
KNOWN_CODES: dict[str, str] = {
    # WAV validation and loading (data-model §1)
    "E-AUDIO-EMPTY": "file is empty",
    "E-AUDIO-TRUNCATED": "header or chunk extends beyond end of file",
    "E-AUDIO-NOT-RIFF": "not a RIFF/WAVE file",
    "E-AUDIO-CHUNK-ORDER": "data chunk before fmt chunk, or fmt missing",
    "E-AUDIO-NO-DATA": "data chunk missing or zero length",
    "E-AUDIO-BLOCK-ALIGN": "data length or block_align inconsistent with the format",
    "E-AUDIO-UNSUPPORTED-FORMAT": "encoding is not PCM 8/16/24/32 or IEEE float 32/64",
    "E-AUDIO-CHANNELS": "channel count outside the configured limit",
    "E-AUDIO-RATE": "sample rate outside the configured range",
    "E-AUDIO-TOO-LARGE": "file or declared data exceeds the byte limit",
    "E-AUDIO-TOO-LONG": "declared duration exceeds the configured limit",
    "E-AUDIO-MEMORY": "estimated working memory exceeds the configured limit",
    "E-AUDIO-NONFINITE": "float samples contain NaN or Inf",
    "E-AUDIO-DECODE": "compressed audio could not be decoded (corrupt, truncated or no audio)",
    "E-AUDIO-DECODER-MISSING": "the optional decoder for compressed audio is not installed",
    # Quantisation
    "E-QUANT-NONFINITE": "log-Mel matrix contains NaN or Inf",
    # PXR (PXR1 refusals carry rule R-01..R-17) and the acoustic profile
    "E-PXR-SYNTAX": "PXR1 document refused by the PXR1 grammar (see rule)",
    "E-PXR-NOT-GRAY": "document is valid PXR1 but a pixel has R != G or G != B",
    "E-PXR-DIMENSION": "dimensions violate the acoustic profile or the configured limit",
    "E-PXR-ENCODE": "matrix cannot be represented in the requested PXR form",
    "E-PNG-UNSUPPORTED": "PNG uses a feature the bounded reader does not accept",
    "E-REFERENCE-CODEC": "the reference cssimg CLI failed or is unavailable",
    # Sidecar
    "E-SIDECAR-MISSING": "sidecar required but absent",
    "E-SIDECAR-SCHEMA": "sidecar JSON invalid, unknown key, wrong type or unsupported version",
    "E-SIDECAR-MISMATCH": "sidecar does not describe this PXR document (hash or dimensions)",
    "E-SIDECAR-CONFIG-MISMATCH": "sidecar feature config id/hash disagree with the request",
    # Pipeline / verification
    "E-VERIFY-MISMATCH": "round-trip verification found a difference; nothing was published",
    "E-OUTPUT-EXISTS": "output exists and --force was not given",
    "E-STORE-EXISTS": "content store entry exists and force was not requested",
    "E-STORE-PATH": "store path is absolute or escapes the store root",
    "E-FEATURE-CONFIG": "feature configuration invalid or unknown",
    "E-CANCELLED": "operation cancelled",
    # Retention, bundles, corpus
    "E-RETENTION-DELETED": "content was deleted under retention policy and may not be regenerated",
    "E-BUNDLE-HASH": "export bundle file failed hash verification",
    "E-BUNDLE-SCHEMA": "export bundle manifest invalid",
    "E-MANIFEST-INVALID": "generation manifest invalid",
    "E-RIGHTS": "rights record missing, invalid or not approved",
    "E-CORPUS-STATE": "corpus operation not valid in the current state",
    "E-SPLIT-FROZEN": "frozen split cannot be modified",
    "E-LEAKAGE": "leakage audit found an unapproved overlap",
    "E-CACHE-MISS": "cache-only mode and the request is not cached",
    "E-CACHE-HASH": "cached synthesis asset failed hash verification",
    "E-MANIFEST-PHONE": "manifest phone symbol outside the declared inventory",
    "E-MANIFEST-VOICE": "manifest voice unknown or its rights are not approved",
    "E-CORPUS-PHONE": "phone symbol outside the declared inventory",
    "E-CORPUS-RECORD": "corpus sample record incomplete or invalid",
    "E-CORPUS-TIMING-UNVERIFIED": "human_verified timing without a passed annotation audit",
    "E-SPLIT-HASH": "frozen manifest failed hash verification",
    # Providers
    "E-PROVIDER-TRANSIENT": "transient provider failure (retryable)",
    "E-PROVIDER-PERMANENT": "permanent provider failure",
    "E-PROVIDER-QUOTA": "provider quota or budget exhausted",
    "E-PROVIDER-UNAVAILABLE": "provider executable or model not available",
    "E-BUDGET-EXHAUSTED": "request budget exhausted; state persisted",
    # Configuration, network, gate
    "E-CONFIG-INVALID": "configuration invalid",
    "E-CONFIG-SECRET": "configuration contains a credential-like key",
    "E-NETWORK-DISABLED": "network access required but disabled",
    "E-ARGS": "invalid command-line arguments",
    "E-GATE-CONFIG": "gate definition invalid",
    "E-GATE-EVIDENCE": "gate evidence invalid",
    "E-INTERNAL": "internal error",
    # Recognition (increment 002, contracts/cli.md §8)
    "E-VOCAB-HOMOPHONE": "two vocabulary words share a pronunciation",
    "E-VOCAB-REF": "vocabulary reference (confusable or lexicon entry) does not resolve",
    "E-VOCAB-OOV": "an OOV word is in the vocabulary or shares a vocabulary pronunciation",
    "E-DICT-SPLIT": "dictionary split is not frozen, is compromised, or a role is wrong",
    "E-DICT-MISSING-WORD": "a vocabulary word has no template (and the build is not partial)",
    "E-DICT-CROSSDUP": "near-duplicate templates of different words",
    "E-DICT-HASH": "dictionary content does not match its hash or block sizes",
    "E-DICT-VERSION": "unknown dictionary format or format version",
    "E-DICT-CONFIG": "input feature config differs from the dictionary's",
    "E-REJECT-SPLIT": "rejection fitting would use non-validation trials",
    "E-REJECT-MISMATCH": "rule was fitted for another matcher, dictionary or representation",
    "E-EVAL-INCOMPARABLE": "evaluation runs differ in split hash or trial set",
    "E-LIMIT-DICT": "dictionary exceeds the template or byte limit",
    "E-LIMIT-INPUT": "recognition input exceeds the duration limit",
    "E-LIMIT-DTW": "DTW work exceeds the cell limit",
}


class PareError(Exception):
    """Base class: a structured refusal or failure with a registered code."""

    exit_code: ClassVar[int] = 5

    def __init__(
        self,
        code: str,
        message: str,
        *,
        field: str | None = None,
        found: Any = None,
        required: Any = None,
        rule: str | None = None,
    ) -> None:
        if code not in KNOWN_CODES:
            raise ValueError(f"unknown refusal code {code!r}")
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.field = field
        self.found = found
        self.required = required
        self.rule = rule

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "field": self.field,
            "found": _jsonable(self.found),
            "required": _jsonable(self.required),
        }
        if self.rule is not None:
            payload["rule"] = self.rule
        return payload


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


class RefusedInput(PareError):
    """Unsupported or malformed input (exit 2)."""

    exit_code = 2


class AudioRefused(RefusedInput):
    pass


class QuantizeRefused(RefusedInput):
    pass


class PxrRefused(RefusedInput):
    """PXR or PNG refusal; PXR1 grammar refusals carry ``rule`` (R-01..R-17)."""


class SidecarRefused(RefusedInput):
    pass


class RetentionRefused(RefusedInput):
    pass


class BundleRefused(RefusedInput):
    pass


class CorpusRefused(RefusedInput):
    pass


class VocabularyRefused(RefusedInput):
    pass


class DictionaryRefused(RefusedInput):
    pass


class RecognitionRefused(RefusedInput):
    """Recognition, rejection-rule and evaluation refusals (including ``E-LIMIT-*``)."""


class VerificationError(PareError):
    """Round-trip verification difference; nothing written (exit 1)."""

    exit_code = 1


class ConfigError(PareError):
    """Invalid configuration or arguments; nothing attempted (exit 4)."""

    exit_code = 4


class ProviderError(PareError):
    """Synthesis provider failure."""

    exit_code = 5


class TransientProviderError(ProviderError):
    pass


class PermanentProviderError(ProviderError):
    pass


class QuotaExceeded(ProviderError):
    """Quota or budget exhausted; state persisted, resumable (exit 6)."""

    exit_code = 6


class Cancelled(PareError):
    exit_code = 6


class NetworkDisabledError(PareError):
    exit_code = 7


class GateError(PareError):
    exit_code = 5


def exit_code_for(exc: BaseException) -> int:
    """Map any exception to the CLI exit code (unexpected exceptions are internal errors)."""
    if isinstance(exc, PareError):
        return exc.exit_code
    return 5
