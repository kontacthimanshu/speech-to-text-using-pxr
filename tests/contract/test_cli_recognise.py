"""T025 - CLI contract for ``dict build|inspect``, ``recognise`` and ``recognise-batch``."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pare.cli.main import main

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "recognition"


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("cli")
    shutil.copytree(FIXTURES, root / "data")
    (root / "pare.toml").write_text('[paths]\ndata_root = "data"\n', encoding="utf-8")
    return root


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    code = main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


@pytest.fixture(scope="module")
def built(project: Path) -> Path:
    code = main(
        [
            "--config",
            str(project / "pare.toml"),
            "dict",
            "build",
            "--split",
            "fixture-v1",
            "--vocabulary",
            str(project / "data" / "vocabulary.toml"),
            "--id",
            "fx",
            "--out",
            str(project / "dicts"),
        ]
    )
    assert code == 0
    return project / "dicts" / "fx.pxrdict"


def _cfg(project: Path) -> list[str]:
    return ["--config", str(project / "pare.toml")]


def _pxr(project: Path, text: str, voice: str = "fixture:low") -> Path:
    for path in sorted((project / "data" / "corpus" / "samples").glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc["intended_text"] == text and doc["split"] == "test" and doc["voice_id"] == voice:
            hex_ = doc["checksums"]["wav"].removeprefix("sha256:")
            return project / "data" / "corpus" / "pxr" / f"{hex_}.pxr"
    raise AssertionError(text)


def test_dict_build_json(project: Path, built: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = _run(
        capsys,
        *_cfg(project),
        "--json",
        "dict",
        "build",
        "--split",
        "fixture-v1",
        "--vocabulary",
        str(project / "data" / "vocabulary.toml"),
        "--id",
        "fx2",
        "--out",
        str(project / "dicts"),
    )
    assert code == 0
    doc = json.loads(out)
    assert doc["status"] == "ok"
    assert doc["dictionary_id"] == "fx2" and doc["n_templates"] == 54
    assert doc["templates_per_word"] == dict.fromkeys(
        ("bad", "bed", "house", "mouse", "no", "yes"), 9
    )
    assert doc["content_sha256"].startswith("sha256:")


def test_dict_inspect_human_and_json(
    project: Path, built: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = _run(capsys, *_cfg(project), "dict", "inspect", str(built))
    assert code == 0 and "fx" in out and "integrity: verified" in out
    code, out, _ = _run(capsys, *_cfg(project), "--json", "dict", "inspect", str(built))
    doc = json.loads(out)
    assert doc["header"]["n_templates"] == 54
    assert doc["counts"]["word_id"]["house"] == 9
    assert set(doc["counts"]) == {"word_id", "voice_id", "source_type"}


def test_dict_inspect_refuses_a_corrupt_dictionary(
    project: Path, built: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = tmp_path / "broken.pxrdict"
    shutil.copytree(built, broken)
    blob = bytearray((broken / "templates.u8").read_bytes())
    blob[0] ^= 1
    (broken / "templates.u8").write_bytes(bytes(blob))
    code, out, _ = _run(capsys, *_cfg(project), "--json", "dict", "inspect", str(broken))
    assert code == 2
    assert json.loads(out)["refusal"]["code"] == "E-DICT-HASH"


def test_recognise_human_output(
    project: Path, built: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = _run(
        capsys, *_cfg(project), "recognise", str(_pxr(project, "house")), "--dict", str(built)
    )
    assert code == 0
    lines = out.splitlines()
    assert lines[0].startswith('uncertain (no rejection rule): best "house"')
    assert lines[1].split() == ["rank", "word", "distance", "best", "template"]
    assert lines[2].split()[:2] == ["1", "house"]


def test_recognise_json_is_one_result_object(
    project: Path, built: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = _run(
        capsys,
        *_cfg(project),
        "--json",
        "recognise",
        str(_pxr(project, "yes")),
        "--dict",
        str(built),
    )
    assert code == 0
    doc = json.loads(out)
    assert doc["schema"] == "pare-recognition-result/1"
    assert doc["candidates"][0]["word"] == "yes"
    assert len(out.strip().splitlines()) == 1


def test_rejected_outcome_still_exits_0(
    project: Path, built: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    silence = _pxr(project, "silence", voice="noise:silence")
    code, out, _ = _run(
        capsys, *_cfg(project), "--json", "recognise", str(silence), "--dict", str(built)
    )
    assert code == 0
    assert json.loads(out)["outcome"] == "rejected"


def test_invalid_input_exits_2(
    project: Path, built: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "bad.pxr"
    bad.write_bytes(b"not a pxr document")
    code, out, _ = _run(
        capsys, *_cfg(project), "--json", "recognise", str(bad), "--dict", str(built)
    )
    assert code == 2
    assert json.loads(out)["status"] == "refused"


def test_recognise_batch_writes_jsonl_in_order(
    project: Path, built: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    for i, word in enumerate(("no", "bed", "mouse")):
        src = _pxr(project, word)
        shutil.copyfile(src, inputs / f"{i}-{word}.pxr")
        shutil.copyfile(
            src.with_name(src.name + ".meta.json"), inputs / f"{i}-{word}.pxr.meta.json"
        )
    out_file = tmp_path / "results.jsonl"
    code, _, _ = _run(
        capsys,
        *_cfg(project),
        "recognise-batch",
        str(inputs),
        "--dict",
        str(built),
        "--out",
        str(out_file),
        "--jobs",
        "2",
    )
    assert code == 0
    rows = [json.loads(line) for line in out_file.read_text(encoding="utf-8").splitlines()]
    assert [r["candidates"][0]["word"] for r in rows] == ["no", "bed", "mouse"]


def test_alignment_png(
    project: Path, built: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pytest.importorskip("matplotlib", reason="BLOCKED: optional extra 'viz' not installed")
    png = tmp_path / "align.png"
    code, _, _ = _run(
        capsys,
        *_cfg(project),
        "recognise",
        str(_pxr(project, "bed")),
        "--dict",
        str(built),
        "--alignment-png",
        str(png),
    )
    assert code == 0
    assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_keep_pxr_with_wav_input(
    project: Path, built: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pxr = _pxr(project, "mouse")
    wav = project / "data" / "corpus" / "audio" / pxr.name.replace(".pxr", ".wav")
    shutil.copyfile(wav, tmp_path / "m.wav")
    code, out, _ = _run(
        capsys,
        *_cfg(project),
        "--json",
        "recognise",
        str(tmp_path / "m.wav"),
        "--dict",
        str(built),
        "--keep-pxr",
        str(tmp_path / "kept"),
    )
    assert code == 0
    assert json.loads(out)["input"]["kind"] == "wav"
    assert (tmp_path / "kept" / "m.pxr").is_file()
