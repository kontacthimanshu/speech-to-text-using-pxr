"""Deny-list of ASR / pretrained-speech modules (Principle II, research R-016, SC-071).

No such module may generate PARE's primary outputs or hidden features. The same list drives the
runtime check here and the lock-file regression test.
"""

from __future__ import annotations

import sys

#: Top-level import names that must never be loaded by PARE.
FORBIDDEN_MODULES: frozenset[str] = frozenset(
    {
        "whisper",
        "faster_whisper",
        "vosk",
        "speech_recognition",
        "transformers",
        "torchaudio",
        "deepspeech",
        "nemo",
        "nemo_toolkit",
        "openai",
        "speechbrain",
        "espnet",
        "pocketsphinx",
        "wav2letter",
        "kaldi",
        "google",  # google.cloud.speech and friends
        "azure",  # azure.cognitiveservices.speech
    }
)

#: Distribution names (as in uv.lock) that must never be dependencies.
FORBIDDEN_PACKAGES: frozenset[str] = frozenset(
    {
        "openai-whisper",
        "faster-whisper",
        "vosk",
        "speechrecognition",
        "transformers",
        "torchaudio",
        "deepspeech",
        "nemo-toolkit",
        "openai",
        "speechbrain",
        "espnet",
        "pocketsphinx",
        "google-cloud-speech",
        "azure-cognitiveservices-speech",
    }
)


def loaded_forbidden_modules() -> list[str]:
    return sorted({name for name in sys.modules if name.split(".")[0] in FORBIDDEN_MODULES})


def assert_no_forbidden_imports() -> None:
    found = loaded_forbidden_modules()
    if found:
        raise RuntimeError(f"forbidden ASR/pretrained-speech modules are loaded: {found}")
