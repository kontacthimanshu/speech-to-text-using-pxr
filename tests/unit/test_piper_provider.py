"""T041 - Piper multi-speaker ``--speaker`` and per-item ``--noise-scale`` (fake executable)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from pare.corpus.providers import EspeakNgProvider, FakeProvider, PiperProvider, SynthesisRequest
from pare.corpus.voices import load_voices

VOICE = "piper:en_US-libritts_r-medium#spk0105"


class _Runner:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str], **_: Any) -> subprocess.CompletedProcess[bytes]:
        self.calls.append(args)
        if "--version" in args:
            return subprocess.CompletedProcess(args, 0, b"piper 1.2.0\n", b"")
        out = (
            args[args.index("--output_file") + 1]
            if "--output_file" in args
            else args[args.index("-w") + 1]
        )
        wav = FakeProvider().synthesize(SynthesisRequest("x", "fake:alpha"), timeout_s=1).wav_bytes
        Path(out).write_bytes(wav)
        return subprocess.CompletedProcess(args, 0, b"", b"")


def _synth(tmp_path: Path, req: SynthesisRequest) -> tuple[list[str], Any]:
    runner = _Runner()
    result = PiperProvider(executable="piper", model_dir=tmp_path, runner=runner).synthesize(
        req, timeout_s=5
    )
    return next(c for c in runner.calls if "--version" not in c), result


def test_speaker_comes_from_the_voice_profile(tmp_path: Path) -> None:
    args, result = _synth(tmp_path, SynthesisRequest("yes.", VOICE))
    assert args[args.index("--speaker") + 1] == str(load_voices()[VOICE].engine["speaker"])
    assert result.engine_args[result.engine_args.index("--speaker") + 1] == "105"


def test_default_noise_scale_is_0667(tmp_path: Path) -> None:
    args, _ = _synth(tmp_path, SynthesisRequest("yes.", VOICE))
    assert args[args.index("--noise-scale") + 1] == "0.667"


def test_per_item_noise_scale_is_passed_and_recorded(tmp_path: Path) -> None:
    args, result = _synth(tmp_path, SynthesisRequest("yes.", VOICE, rate=1.04, noise_scale=0.5))
    assert args[args.index("--noise-scale") + 1] == "0.5"
    assert result.engine_args[result.engine_args.index("--noise-scale") + 1] == "0.5"
    assert args[args.index("--length-scale") + 1] == f"{1 / 1.04:.4g}"


def test_noise_scale_changes_the_request_hash_but_unset_keeps_phase1_hash() -> None:
    plain = SynthesisRequest("yes.", VOICE)
    assert "noise_scale" not in plain.to_dict()
    assert SynthesisRequest("yes.", VOICE, noise_scale=0.5).sha256 != plain.sha256


def test_espeak_passes_variant_and_pitch() -> None:
    runner = _Runner()
    voice = next(v for v in load_voices().values() if v.provider == "espeak-ng")
    EspeakNgProvider(executable="espeak-ng", runner=runner).synthesize(
        SynthesisRequest("yes.", voice.voice_id, rate=1.1, pitch_semitones=2.0), timeout_s=5
    )
    args = next(c for c in runner.calls if "--version" not in c)
    assert args[args.index("-v") + 1] == voice.engine["voice"]
    assert args[args.index("-p") + 1] == "58"
    assert args[args.index("-s") + 1] == str(round(175 * 1.1))
