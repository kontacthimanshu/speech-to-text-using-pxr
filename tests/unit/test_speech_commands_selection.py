"""T058 - deterministic Speech Commands selection and single-pass fetch from a local archive."""

from __future__ import annotations

import io
import tarfile
from pathlib import Path

import numpy as np

from pare.audio.encode import pcm16_wav_bytes
from pare.corpus.fetch import fetch_speech_commands_selection, select_takes


def test_selection_rule() -> None:
    takes = {
        "yes": {
            "bbb": [f"bbb_nohash_{i}.wav" for i in (4, 0, 1, 2, 3, 5)],
            "aaa": [f"aaa_nohash_{i}.wav" for i in range(5)],
            "ccc": [f"ccc_nohash_{i}.wav" for i in range(4)],  # too few takes
            "ddd": [f"ddd_nohash_{i}.wav" for i in range(5)],
            "eee": [f"eee_nohash_{i}.wav" for i in range(7)],  # beyond 3 speakers
        },
        "no": {"aaa": [f"aaa_nohash_{i}.wav" for i in range(5)]},
    }
    roles, short = select_takes(takes)
    assert short == ["no"]
    yes = {k: v for k, v in roles.items() if k.startswith("yes/")}
    assert {k.split("/")[1].split("_")[0] for k in yes} == {"aaa", "bbb", "ddd"}
    assert roles["yes/bbb_nohash_0.wav"] == "reference"
    assert roles["yes/bbb_nohash_1.wav"] == "validation"
    assert [roles[f"yes/bbb_nohash_{i}.wav"] for i in (2, 3, 4)] == ["test"] * 3
    assert "yes/bbb_nohash_5.wav" not in roles
    assert len(yes) == 15


def _archive(path: Path) -> None:
    wav = pcm16_wav_bytes(0.1 * np.sin(np.arange(16000) / 5), 16000)
    with tarfile.open(path, "w:gz") as tar:
        names = [f"./yes/s{k}_nohash_{i}.wav" for k in range(4) for i in range(5)]
        names += ["./bed/s0_nohash_0.wav", "./_background_noise_/white_noise.wav", "./README.md"]
        for name in names:
            info = tarfile.TarInfo(name)
            data = wav if name.endswith(".wav") else b"readme"
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))


def test_single_pass_fetch_from_local_archive(tmp_path: Path) -> None:
    archive = tmp_path / "sc.tar.gz"
    _archive(archive)
    record = fetch_speech_commands_selection(tmp_path / "out", ["yes", "bed"], archive=archive)
    out = tmp_path / "out"
    assert len(record["roles"]) == 15  # type: ignore[arg-type]
    assert record["words_without_enough_speakers"] == ["bed"]
    assert record["background_noise"] == ["_background_noise_/white_noise.wav"]
    assert sorted(p.name for p in (out / "yes").iterdir())[:2] == [
        "s0_nohash_0.wav",
        "s0_nohash_1.wav",
    ]
    assert not (out / "yes" / "s3_nohash_0.wav").exists()
    assert not (out / ".staging").exists()
    assert (out / "ATTRIBUTION.md").is_file()
