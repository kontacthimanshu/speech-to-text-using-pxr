"""T024 - the primary path reads only PXR, sidecar and dictionary files (SC-208, Principle I)."""

from __future__ import annotations

import shutil
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from pare.corpus.registry import CorpusStore
from pare.recognition import recognise

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


class _Trace:
    def __init__(self) -> None:
        self.active = False
        self.opened: list[Path] = []

    def hook(self, event: str, args: tuple[Any, ...]) -> None:
        if self.active and event == "open" and args and isinstance(args[0], (str, Path)):
            self.opened.append(Path(args[0]))


_TRACE = _Trace()
sys.addaudithook(_TRACE.hook)


@pytest.fixture
def trace() -> Iterator[_Trace]:
    _TRACE.opened = []
    _TRACE.active = True
    try:
        yield _TRACE
    finally:
        _TRACE.active = False


def _word_test(samples: Any) -> Any:
    return next(t for t in samples["test"] if t[0].target_kind == "word")


def test_pxr_input_opens_only_the_pxr_and_its_sidecar(
    recognition_fixture_dictionary: Any, recognition_fixture_samples: Any, trace: Any
) -> None:
    _, pxr, side = _word_test(recognition_fixture_samples)
    trace.active = False
    recognise(pxr, recognition_fixture_dictionary)  # warm caches and lazy imports
    trace.opened = []
    trace.active = True
    recognise(pxr, recognition_fixture_dictionary)
    data_files = {p.resolve() for p in trace.opened if p.suffix not in (".py", ".pyc")}
    assert data_files == {Path(pxr).resolve(), Path(side).resolve()}


def test_dictionary_load_opens_only_dictionary_files(
    recognition_fixture_dictionary: Any, trace: Any
) -> None:
    from pare.dictionary.format import load_dictionary

    trace.opened = []
    load_dictionary(recognition_fixture_dictionary.path)
    names = {p.name for p in trace.opened if p.suffix not in (".py", ".pyc")}
    assert names == {"dictionary.json", "templates.u8"}


def test_wav_input_matching_reads_no_audio_or_float_features(
    recognition_fixture_dictionary: Any,
    recognition_fixture_samples: Any,
    tmp_path: Path,
    trace: Any,
) -> None:
    sample, _, _ = _word_test(recognition_fixture_samples)
    wav = tmp_path / "in.wav"
    shutil.copyfile(CorpusStore(FIXTURES).audio_path(sample.checksums["wav"]), wav)
    trace.active = False
    recognise(wav, recognition_fixture_dictionary)  # warm
    trace.opened = []
    trace.active = True
    result = recognise(wav, recognition_fixture_dictionary)
    opened = [p for p in trace.opened if p.suffix not in (".py", ".pyc")]
    assert {p.resolve() for p in opened if p.suffix == ".wav"} == {wav.resolve()}
    assert not [p for p in opened if p.suffix in (".npy", ".pcm16", ".pcm")]
    assert result.input.kind == "wav"
