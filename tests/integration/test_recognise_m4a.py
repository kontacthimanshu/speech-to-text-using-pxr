"""``.m4a`` input to ``recognise()`` and the CLI: decoded once to WAV, then the unchanged Phase 1
WAV -> PXR conversion, so recognition still reads only the published PXR and its sidecar."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from pare.audio import load_wav
from pare.cli.main import main
from pare.config.limits import Limits
from pare.corpus.registry import CorpusStore
from pare.recognition import recognise, recognise_batch

pytestmark = pytest.mark.m4a

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


def _word_sample(samples: Any, word: str) -> Any:
    return next(
        t[0]
        for t in samples["test"]
        if t[0].normalized_text == word and not t[0].synthesis_settings.get("fixed_role")
    )


def _as_m4a(sample: Any, out: Path, make_m4a: Any) -> tuple[Path, Path]:
    wav = CorpusStore(FIXTURES).audio_path(sample.checksums["wav"])
    raw = load_wav(wav, Limits())
    return make_m4a(out, raw.samples.T, raw.info.sample_rate_hz), wav


@pytest.mark.parametrize("word", ["house", "mouse", "yes"])
def test_m4a_ranks_like_its_wav(
    word: str,
    recognition_fixture_dictionary: Any,
    recognition_fixture_samples: Any,
    tmp_path: Path,
    make_m4a: Any,
) -> None:
    sample = _word_sample(recognition_fixture_samples, word)
    m4a, wav = _as_m4a(sample, tmp_path / f"{word}.m4a", make_m4a)
    from_wav = recognise(wav, recognition_fixture_dictionary)
    from_m4a = recognise(m4a, recognition_fixture_dictionary, keep_pxr=tmp_path / "kept")
    assert from_m4a.candidates[0].word == from_wav.candidates[0].word == word
    assert from_m4a.input.kind == "m4a"
    assert from_m4a.input.sha256 == "sha256:" + hashlib.sha256(m4a.read_bytes()).hexdigest()
    assert from_m4a.input.decoder is not None and from_m4a.input.decoder.startswith("aac via pyav ")
    assert from_m4a.input.converted_with == "pare-logmel-ref-v1"
    assert from_m4a.input.sidecar is True and from_m4a.input.pxr_sha256 is not None
    assert (tmp_path / "kept" / f"{word}.pxr").is_file()
    assert from_wav.input.decoder is None  # only compressed inputs name a decoder


def test_corrupt_m4a_is_refused(recognition_fixture_dictionary: Any, tmp_path: Path) -> None:
    from pare.errors import AudioRefused

    bad = tmp_path / "bad.m4a"
    bad.write_bytes(b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 40)
    with pytest.raises(AudioRefused) as err:
        recognise(bad, recognition_fixture_dictionary)
    assert err.value.code == "E-AUDIO-DECODE"


def test_batch_accepts_m4a(
    recognition_fixture_dictionary: Any,
    recognition_fixture_samples: Any,
    tmp_path: Path,
    make_m4a: Any,
) -> None:
    sample = _word_sample(recognition_fixture_samples, "bed")
    m4a, wav = _as_m4a(sample, tmp_path / "bed.m4a", make_m4a)
    results = list(recognise_batch([wav, m4a], recognition_fixture_dictionary))
    assert [r.input.kind for r in results] == ["wav", "m4a"]


def test_cli_recognise_and_batch_directory(
    recognition_fixture_samples: Any,
    tmp_path: Path,
    make_m4a: Any,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import shutil

    shutil.copytree(FIXTURES, tmp_path / "data")
    (tmp_path / "pare.toml").write_text('[paths]\ndata_root = "data"\n', encoding="utf-8")
    cfg = ["--config", str(tmp_path / "pare.toml")]
    assert (
        main(
            [
                *cfg,
                "dict",
                "build",
                "--split",
                "fixture-v1",
                "--vocabulary",
                str(tmp_path / "data" / "vocabulary.toml"),
                "--id",
                "fx",
                "--out",
                str(tmp_path / "dicts"),
            ]
        )
        == 0
    )
    capsys.readouterr()
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    m4a, _ = _as_m4a(_word_sample(recognition_fixture_samples, "house"), inputs / "a.m4a", make_m4a)
    dictionary = str(tmp_path / "dicts" / "fx.pxrdict")
    code = main([*cfg, "--json", "recognise", str(m4a), "--dict", dictionary])
    doc = json.loads(capsys.readouterr().out)
    assert code == 0 and doc["input"]["kind"] == "m4a" and doc["candidates"][0]["word"] == "house"
    out = tmp_path / "batch.jsonl"
    code = main([*cfg, "recognise-batch", str(inputs), "--dict", dictionary, "--out", str(out)])
    lines = out.read_text(encoding="utf-8").splitlines()
    assert code == 0 and len(lines) == 1 and json.loads(lines[0])["input"]["kind"] == "m4a"
