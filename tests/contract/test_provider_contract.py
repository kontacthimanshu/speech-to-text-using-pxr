"""T078 - SynthesisProvider contract over Fake, Cached and (when installed) Piper / eSpeak NG."""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from pare.audio import load_wav_bytes
from pare.config.limits import Limits
from pare.corpus.providers import (
    CachedProvider,
    EspeakNgProvider,
    FakeProvider,
    PiperProvider,
    SynthesisRequest,
    store_in_cache,
)
from pare.corpus.voices import load_voices
from pare.errors import PermanentProviderError, TransientProviderError

SECRET = "pare-test-secret-value-9f3c"


def _fake(tmp_path: Path) -> tuple[Any, str]:
    return FakeProvider(), "fake:alpha"


def _cached(tmp_path: Path) -> tuple[Any, str]:
    fake = FakeProvider()
    req = SynthesisRequest(text="yes", voice_id="fake:alpha")
    store_in_cache(tmp_path / "cache", req, fake.synthesize(req, timeout_s=5))
    return CachedProvider(tmp_path / "cache"), "fake:alpha"


def _piper(tmp_path: Path) -> tuple[Any, str]:
    return PiperProvider(), "piper:en_US-libritts_r-medium#spk0012"


def _espeak(tmp_path: Path) -> tuple[Any, str]:
    return EspeakNgProvider(), "espeak-ng:en-us+m3"


PROVIDERS = [
    pytest.param(_fake, id="fake"),
    pytest.param(_cached, id="cached"),
    pytest.param(_piper, id="piper", marks=pytest.mark.piper),
    pytest.param(_espeak, id="espeak", marks=pytest.mark.espeak),
]


@pytest.mark.parametrize("factory", PROVIDERS)
def test_contract(
    factory: Any, tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PARE_TEST_TOKEN", SECRET)
    caplog.set_level(logging.DEBUG)
    provider, voice = factory(tmp_path)
    caps = provider.capabilities()
    for field in ("provider_id", "phoneme_input", "ssml", "rate", "pitch", "seed", "network"):
        assert hasattr(caps, field)
    voices = provider.list_voices()
    assert voices and all(v.licence for v in voices)
    result = provider.synthesize(SynthesisRequest(text="yes", voice_id=voice), timeout_s=30)
    assert result.wav_bytes[:4] == b"RIFF"
    assert load_wav_bytes(result.wav_bytes, Limits()).info.frame_count > 0
    assert isinstance(result.engine_args, list) and result.engine_version
    rendered = repr(result) + caplog.text
    assert SECRET not in rendered
    assert all(SECRET not in v for v in os.environ.values() if v != SECRET)


def test_fake_faults_map_to_error_classes() -> None:
    fake = FakeProvider(faults={"yes": ["timeout", "permanent"]})
    req = SynthesisRequest(text="yes", voice_id="fake:alpha")
    with pytest.raises(TransientProviderError):
        fake.synthesize(req, timeout_s=1)
    with pytest.raises(PermanentProviderError):
        fake.synthesize(req, timeout_s=1)
    assert fake.synthesize(req, timeout_s=1).wav_bytes[:4] == b"RIFF"


def test_bad_voice_is_permanent() -> None:
    with pytest.raises(PermanentProviderError):
        FakeProvider().synthesize(SynthesisRequest(text="yes", voice_id="fake:nobody"), timeout_s=1)


def test_cached_miss_and_tamper(tmp_path: Path) -> None:
    cached = CachedProvider(tmp_path / "cache")
    req = SynthesisRequest(text="no", voice_id="fake:alpha")
    with pytest.raises(PermanentProviderError) as info:
        cached.synthesize(req, timeout_s=1)
    assert info.value.code == "E-CACHE-MISS"
    path = store_in_cache(tmp_path / "cache", req, FakeProvider().synthesize(req, timeout_s=1))
    path.write_bytes(path.read_bytes()[:-2] + b"\x00\x01")
    with pytest.raises(PermanentProviderError) as info2:
        cached.synthesize(req, timeout_s=1)
    assert info2.value.code == "E-CACHE-HASH"


class _Runner:
    """Records subprocess invocations instead of running engines."""

    def __init__(self, returncode: int = 0, raise_timeout: bool = False) -> None:
        self.calls: list[dict[str, Any]] = []
        self.returncode = returncode
        self.raise_timeout = raise_timeout

    def __call__(self, args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        self.calls.append({"args": args, **kwargs})
        if self.raise_timeout:
            raise subprocess.TimeoutExpired(args, kwargs.get("timeout", 0))
        if "--version" in args:
            return subprocess.CompletedProcess(args, 0, b"engine 1.2.3\n", b"")
        out = next((a for a in args if a.endswith(".wav")), None)
        if out is None and "-w" in args:
            out = args[args.index("-w") + 1]
        if out is not None and self.returncode == 0:
            req = SynthesisRequest(text="x", voice_id="fake:alpha")
            Path(out).write_bytes(FakeProvider().synthesize(req, timeout_s=1).wav_bytes)
        return subprocess.CompletedProcess(args, self.returncode, b"", b"boom")


def test_piper_invocation_is_list_args_without_shell(tmp_path: Path) -> None:
    runner = _Runner()
    piper = PiperProvider(executable="piper", model_dir=tmp_path, runner=runner)
    req = SynthesisRequest(
        text="say; rm -rf / yes", voice_id="piper:en_US-libritts_r-medium#spk0012", rate=1.25
    )
    result = piper.synthesize(req, timeout_s=5)
    synth = next(c for c in runner.calls if "--version" not in c["args"])
    assert isinstance(synth["args"], list) and synth.get("shell") in (None, False)
    assert synth["input"] == b"say; rm -rf / yes"  # text via stdin, never on the command line
    args = synth["args"]
    assert args[args.index("--speaker") + 1] == "12"
    assert args[args.index("--length-scale") + 1] == "0.8"
    assert result.engine_version == "engine 1.2.3"
    # recorded engine args: run-specific temp paths and absolute model paths are not recorded
    assert result.engine_args[result.engine_args.index("--output_file") + 1] == "{out}"
    assert result.engine_args[result.engine_args.index("--model") + 1] == (
        "en_US-libritts_r-medium.onnx"
    )
    assert str(tmp_path) not in " ".join(result.engine_args)
    assert "pitch" in result.unsupported


def test_espeak_invocation_and_phoneme_input(tmp_path: Path) -> None:
    runner = _Runner()
    espeak = EspeakNgProvider(executable="espeak-ng", runner=runner)
    req = SynthesisRequest(
        text="bat",
        voice_id="espeak-ng:en-us+m3",
        rate=1.1,
        pitch_semitones=2,
        phonemes=("B", "AE", "T"),
    )
    espeak.synthesize(req, timeout_s=5)
    synth = next(c for c in runner.calls if "--version" not in c["args"])
    args = synth["args"]
    assert synth.get("shell") in (None, False) and "--stdin" in args
    assert args[args.index("-v") + 1] == "en-us+m3"
    assert args[args.index("-s") + 1] == str(round(175 * 1.1))  # words per minute
    assert args[args.index("-p") + 1] == "58"  # 50 + 4 * 2 semitones
    assert synth["input"] == b"[[bat]]"  # eSpeak mnemonics from the inventory


def test_engine_timeout_and_failure(tmp_path: Path) -> None:
    req = SynthesisRequest(text="yes", voice_id="espeak-ng:en-us+m3")
    with pytest.raises(TransientProviderError):
        EspeakNgProvider(executable="espeak-ng", runner=_Runner(raise_timeout=True)).synthesize(
            req, timeout_s=1
        )
    with pytest.raises(PermanentProviderError):
        EspeakNgProvider(executable="espeak-ng", runner=_Runner(returncode=1)).synthesize(
            req, timeout_s=1
        )
    with pytest.raises(PermanentProviderError):
        EspeakNgProvider(executable="espeak-ng", runner=_Runner()).synthesize(
            SynthesisRequest(text="yes", voice_id="espeak-ng:xx-unknown"), timeout_s=1
        )


def test_voice_registry_records_licence_and_groups() -> None:
    voices = load_voices()
    piper = [v for v in voices.values() if v.provider == "piper"]
    # The Phase 1 pair are two speakers of one base model (never independent engines); Phase 2
    # adds further base models deliberately (ADR 0003).
    phase1 = [v for v in piper if v.base_model_id == "en_US-libritts_r-medium"]
    assert len(phase1) >= 2
    assert len({v.identity_group for v in piper}) == len(piper)
    assert len([v for v in voices.values() if v.provider == "espeak-ng"]) >= 2
    assert all(v.licence and v.rights_ref for v in voices.values())
