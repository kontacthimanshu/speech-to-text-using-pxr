"""T009 - the ``pare-pxrdict`` v1 format (contracts/dictionary-format.md).

Expected bytes and hashes are rebuilt here from the contract's formulas with ``json`` and
``hashlib`` directly, never with the writer under test.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from pare.config.schemas import RecognitionLimits
from pare.dictionary.format import (
    BLOB_NAME,
    JSON_NAME,
    DictionaryHeader,
    TemplateEntry,
    load_dictionary,
    write_dictionary,
)
from pare.errors import DictionaryRefused, RecognitionRefused
from pare.pxr.acoustic import gray_to_rgb
from pare.pxr.port import get_codec

N_MELS = 80


def _header(**over: Any) -> DictionaryHeader:
    base: dict[str, Any] = {
        "dictionary_id": "d-test",
        "vocabulary_id": "t",
        "vocabulary_sha256": "sha256:" + "a" * 64,
        "split_id": "s",
        "split_frozen_sha256": "sha256:" + "b" * 64,
        "feature_config_id": "pare-logmel-ref-v1",
        "mapping_id": "pare-gray-fixed-v1",
        "template_rule": "all-reference-v1",
        "builder_version": "0.0.0-test",
    }
    return DictionaryHeader(**{**base, **over})


def _block(n_frames: int, seed: int) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, 256, (N_MELS, n_frames), dtype=np.uint8)


def _sha(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _templates(blocks: dict[tuple[str, str, str], np.ndarray]) -> list[tuple[TemplateEntry, Any]]:
    codec = get_codec("native")
    out = []
    for (word, voice, sample), block in blocks.items():
        entry = TemplateEntry(
            template_id=f"{word}/{voice}/{sample}",
            word_id=word,
            voice_id=voice,
            identity_group=voice,
            source_type="synthetic",
            sample_id=sample,
            pxr_sha256=_sha(codec.encode(gray_to_rgb(block), profile="readable")),
            n_mels=N_MELS,
            n_frames=block.shape[1],
            offset=0,
        )
        out.append((entry, block))
    return out


@pytest.fixture
def blocks() -> dict[tuple[str, str, str], np.ndarray]:
    # Deliberately unsorted: the writer must sort by (word_id, voice_id, sample_id).
    return {
        ("yes", "v2", "s3"): _block(31, 1),
        ("no", "v1", "s1"): _block(20, 2),
        ("yes", "v1", "s2"): _block(25, 3),
    }


@pytest.fixture
def written(tmp_path: Path, blocks: dict[tuple[str, str, str], np.ndarray]) -> Path:
    path = tmp_path / "d-test.pxrdict"
    write_dictionary(path, _header(), _templates(blocks))
    return path


def test_directory_has_exactly_two_files(written: Path) -> None:
    assert sorted(p.name for p in written.iterdir()) == sorted([JSON_NAME, BLOB_NAME])
    assert (JSON_NAME, BLOB_NAME) == ("dictionary.json", "templates.u8")


def test_json_is_canonical_compact_sorted_lf(written: Path) -> None:
    raw = (written / JSON_NAME).read_bytes()
    doc = json.loads(raw)
    expected = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    assert raw == expected.encode("utf-8")
    assert b"\r" not in raw


def test_sorted_templates_offsets_and_blob(
    written: Path, blocks: dict[tuple[str, str, str], np.ndarray]
) -> None:
    doc = json.loads((written / JSON_NAME).read_bytes())
    keys = [(t["word_id"], t["voice_id"], t["sample_id"]) for t in doc["templates"]]
    assert keys == [("no", "v1", "s1"), ("yes", "v1", "s2"), ("yes", "v2", "s3")]
    assert [t["offset"] for t in doc["templates"]] == [0, 80 * 20, 80 * 20 + 80 * 25]
    blob = (written / BLOB_NAME).read_bytes()
    assert len(blob) == 80 * (20 + 25 + 31)
    expected = b"".join(np.ascontiguousarray(blocks[k]).tobytes() for k in keys)
    assert blob == expected
    header = doc["header"]
    assert (header["format"], header["format_version"]) == ("pare-pxrdict", 1)
    assert (header["n_templates"], header["n_words"], header["partial"]) == (3, 2, False)


def test_content_hash_formula(written: Path) -> None:
    doc = json.loads((written / JSON_NAME).read_bytes())
    claimed = doc["header"]["content_sha256"]
    doc["header"]["content_sha256"] = ""
    body = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    assert claimed == _sha(body.encode("utf-8") + (written / BLOB_NAME).read_bytes())
    assert load_dictionary(written).header.content_sha256 == claimed


def test_blocks_reencode_to_their_pxr_hash(written: Path) -> None:
    loaded = load_dictionary(written)
    codec = get_codec("native")
    for entry in loaded.templates:
        block = loaded.matrix(entry.template_id)
        assert block.dtype == np.uint8 and block.shape == (80, entry.n_frames)
        assert _sha(codec.encode(gray_to_rgb(block), profile="readable")) == entry.pxr_sha256


def _rewrite_json(path: Path, edit: Any) -> None:
    doc = json.loads((path / JSON_NAME).read_bytes())
    edit(doc)
    text = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    (path / JSON_NAME).write_bytes(text.encode("utf-8"))


def test_unknown_format_version_is_refused(written: Path) -> None:
    _rewrite_json(written, lambda d: d["header"].update(format_version=2))
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(written)
    assert err.value.code == "E-DICT-VERSION"


def test_unknown_format_is_refused(written: Path) -> None:
    _rewrite_json(written, lambda d: d["header"].update(format="other"))
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(written)
    assert err.value.code == "E-DICT-VERSION"


def test_a_flipped_blob_byte_is_refused(written: Path) -> None:
    blob = bytearray((written / BLOB_NAME).read_bytes())
    blob[100] ^= 0x01
    (written / BLOB_NAME).write_bytes(bytes(blob))
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(written)
    assert err.value.code == "E-DICT-HASH"


def test_an_edited_template_record_is_refused(written: Path) -> None:
    _rewrite_json(written, lambda d: d["templates"][0].update(voice_id="vX"))
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(written)
    assert err.value.code == "E-DICT-HASH"


def test_blob_size_mismatch_is_refused(written: Path) -> None:
    (written / BLOB_NAME).write_bytes((written / BLOB_NAME).read_bytes() + b"\x00")
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(written)
    assert err.value.code == "E-DICT-HASH"


@pytest.mark.parametrize(
    "limits",
    [RecognitionLimits(max_templates=2), RecognitionLimits(max_dict_bytes=80 * 70)],
)
def test_limits_are_checked_from_the_header_before_the_blob(
    written: Path, limits: RecognitionLimits, file_access_recorder: Any
) -> None:
    with pytest.raises(RecognitionRefused) as err:
        load_dictionary(written, limits=limits)
    assert err.value.code == "E-LIMIT-DICT"
    assert not any(Path(p).name == BLOB_NAME for p in file_access_recorder.paths)


def test_formal_load_refuses_partial_and_other_vocabulary(
    tmp_path: Path, blocks: dict[tuple[str, str, str], np.ndarray]
) -> None:
    path = tmp_path / "p.pxrdict"
    write_dictionary(path, _header(partial=True), _templates(blocks))
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(path, formal=True)
    assert err.value.code == "E-DICT-MISSING-WORD"
    assert load_dictionary(path).header.partial is True


def test_writing_twice_gives_identical_bytes(
    tmp_path: Path, blocks: dict[tuple[str, str, str], np.ndarray]
) -> None:
    a, b = tmp_path / "a.pxrdict", tmp_path / "b.pxrdict"
    ha = write_dictionary(a, _header(), _templates(blocks))
    hb = write_dictionary(b, _header(), _templates(dict(reversed(list(blocks.items())))))
    assert ha == hb
    for name in (JSON_NAME, BLOB_NAME):
        assert (a / name).read_bytes() == (b / name).read_bytes()


# --- integrity refusals (contracts/dictionary-format.md "Loading") -----------------------------


def test_a_directory_without_dictionary_json_is_refused(tmp_path: Path) -> None:
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(tmp_path)
    assert err.value.code == "E-DICT-VERSION"


def test_unreadable_dictionary_json_is_refused(written: Path) -> None:
    (written / JSON_NAME).write_bytes(b"\xff\xfe not json")
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(written)
    assert err.value.code == "E-DICT-VERSION"


def test_dictionary_json_over_the_byte_limit_is_refused_before_parsing(written: Path) -> None:
    with pytest.raises(RecognitionRefused) as err:
        load_dictionary(written, limits=RecognitionLimits(max_dict_bytes=16))
    assert err.value.code == "E-LIMIT-DICT"


def test_schema_violation_is_refused(written: Path) -> None:
    _rewrite_json(written, lambda d: d["templates"][0].pop("word_id"))
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(written)
    assert err.value.code == "E-DICT-HASH"


def test_non_contiguous_offsets_are_refused(written: Path) -> None:
    def shift(doc: dict[str, Any]) -> None:
        doc["templates"][1]["offset"] += 1

    _rewrite_json(written, shift)
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(written)
    assert err.value.code == "E-DICT-HASH" and "contiguous" in err.value.message


def test_a_missing_blob_is_refused(written: Path) -> None:
    (written / BLOB_NAME).unlink()
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(written)
    assert err.value.code == "E-DICT-HASH"


def test_formal_load_checks_the_vocabulary_hash(written: Path) -> None:
    with pytest.raises(DictionaryRefused) as err:
        load_dictionary(written, formal=True, expect_vocabulary_sha256="sha256:" + "c" * 64)
    assert err.value.code == "E-DICT-MISSING-WORD"
    loaded = load_dictionary(written, formal=True, expect_vocabulary_sha256="sha256:" + "a" * 64)
    assert loaded.word_ids == ["no", "yes"]
    assert loaded.entry("no/v1/s1").word_id == "no"


def test_writer_refuses_a_block_that_is_not_a_matrix(
    tmp_path: Path, blocks: dict[tuple[str, str, str], np.ndarray]
) -> None:
    entries = _templates(blocks)
    entries[0] = (entries[0][0], entries[0][1][None, :, :])
    with pytest.raises(ValueError, match="uint8"):
        write_dictionary(tmp_path / "bad.pxrdict", _header(), entries)
