"""T043 - real background noise cut into 1 s segments (R2-009)."""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import numpy as np

from pare.audio.encode import pcm16_wav_bytes
from pare.corpus.noise_segments import plan_segments, segment_file
from pare.corpus.registry import CorpusStore
from pare.corpus.rights import RightsRecord

RIGHTS = RightsRecord(
    rights_id="rights_test_noise",
    kind="dataset_licence",
    licence_id="CC-BY-4.0",
    attribution="test",
    source_url="https://example.invalid",
    rights_status="approved",
)


def test_plan_is_non_overlapping_first_third_validation() -> None:
    segs = plan_segments("sha256:x", "dishes", 10.5)
    assert len(segs) == 10
    assert [(s.start_s, s.end_s) for s in segs[:2]] == [(0.0, 1.0), (1.0, 2.0)]
    assert all(a.end_s <= b.start_s for a, b in pairwise(segs))
    assert [s.role for s in segs] == ["validation"] * 3 + ["test"] * 7
    assert len({s.sample_id for s in segs}) == 10


def test_ids_are_deterministic() -> None:
    a = plan_segments("sha256:x", "dishes", 6.0)
    b = plan_segments("sha256:x", "dishes", 6.0)
    assert [s.sample_id for s in a] == [s.sample_id for s in b]
    assert a[0].sample_id != plan_segments("sha256:y", "dishes", 6.0)[0].sample_id


def test_segment_file_registers_non_speech_samples_with_rights(tmp_path: Path) -> None:
    rng = np.random.default_rng(0)
    wav = tmp_path / "running_tap.wav"
    wav.write_bytes(pcm16_wav_bytes(0.1 * rng.normal(size=16000 * 4 + 500), 16000))
    store = CorpusStore(tmp_path / "data")
    samples = segment_file(wav, store, RIGHTS)
    assert len(samples) == 4
    s = samples[0]
    assert s.accepted and s.target_kind == "non_speech" and s.rights_ref == "rights_test_noise"
    assert s.synthesis_settings["trial_source"] == "real_noise"
    assert s.synthesis_settings["grid_role"] == "validation"
    assert [x.synthesis_settings["grid_role"] for x in samples] == ["validation"] + ["test"] * 3
    assert float(s.audio_params["duration_s"]) == 1.0
    assert store.get_rights("rights_test_noise") is not None
    assert len({x.recording_id for x in samples}) == 4
    again = segment_file(wav, store, RIGHTS)
    assert [x.sample_id for x in again] == [x.sample_id for x in samples]


def test_cli_segment_noise(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    import json

    from pare.cli.main import main

    wav = tmp_path / "tap.wav"
    wav.write_bytes(pcm16_wav_bytes(0.1 * np.random.default_rng(1).normal(size=16000 * 6), 16000))
    rights = tmp_path / "r.toml"
    rights.write_text(
        'rights_id = "rights_t"\nkind = "dataset_licence"\nlicence_id = "CC-BY-4.0"\n'
        'attribution = "t"\nsource_url = "x"\nrights_status = "approved"\n',
        encoding="utf-8",
    )
    (tmp_path / "pare.toml").write_text('[paths]\ndata_root = "data"\n', encoding="utf-8")
    code = main(
        [
            "--config",
            str(tmp_path / "pare.toml"),
            "--json",
            "corpus",
            "segment-noise",
            str(wav),
            "--rights",
            str(rights),
        ]
    )
    doc = json.loads(capsys.readouterr().out)
    assert code == 0 and doc["total"] == {"validation": 2, "test": 4}
