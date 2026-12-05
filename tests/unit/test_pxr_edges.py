"""PXR adapter edge cases: reference CLI outcomes, PNG reader, sidecar schema, acoustic profile
(FR-005, FR-006, FR-052)."""

from __future__ import annotations

import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest

from pare.config.loader import config_from_dict
from pare.errors import ConfigError, PareError, PxrRefused, SidecarRefused, VerificationError
from pare.pipeline import convert
from pare.pxr import PxrLimits, get_codec, read_acoustic_pxr
from pare.pxr import acoustic as acoustic_module
from pare.pxr.acoustic import DecodedPxrMatrix, TimingUnknownMatrix, decode_acoustic_document
from pare.pxr.png import read_png, write_png_rgb8
from pare.pxr.reference import ReferenceCssimgCodec, locate_cli
from pare.pxr.sidecar import parse_sidecar

SIGNALS = Path(__file__).resolve().parents[2] / "fixtures" / "signals"


# --- reference CLI outcomes, driven through a stand-in executable (the Python interpreter) ---


def _python_cli(timeout_s: float = 30.0) -> ReferenceCssimgCodec:
    return ReferenceCssimgCodec(cli=sys.executable, timeout_s=timeout_s)


def _script(code: str) -> list[str]:
    return ["-c", code]


def test_reference_exit_codes_map_to_errors() -> None:
    codec = _python_cli()
    assert codec._run(_script("print('ok')")).strip() == "ok"
    with pytest.raises(PxrRefused) as refused:
        codec._run(_script("import sys; print('rule R-07 broken'); sys.exit(2)"))
    assert refused.value.rule == "R-07"
    with pytest.raises(PxrRefused) as no_rule:
        codec._run(_script("import sys; sys.exit(2)"))
    assert no_rule.value.rule is None
    with pytest.raises(VerificationError):
        codec._run(_script("import sys; sys.exit(1)"))
    with pytest.raises(ConfigError):
        codec._run(_script("import sys; sys.exit(4)"))
    with pytest.raises(PareError) as other:
        codec._run(_script("import sys; sys.exit(3)"))
    assert other.value.code == "E-REFERENCE-CODEC"


def test_reference_timeout() -> None:
    with pytest.raises(PareError, match="timed out"):
        _python_cli(timeout_s=0.2)._run(_script("import time; time.sleep(10)"))


def test_reference_cli_location(tmp_path: Path) -> None:
    assert locate_cli(tmp_path / "missing.exe") is None
    dll = tmp_path / "Cssimg.Cli.dll"
    assert locate_cli(dll) is None  # not built
    dll.write_bytes(b"")
    found = locate_cli(dll)
    assert found is None or found[-1] == str(dll)  # needs dotnet on PATH
    with pytest.raises(PareError) as info:
        ReferenceCssimgCodec(cli=tmp_path / "missing.exe")._run(["--version"])
    assert info.value.code == "E-REFERENCE-CODEC"


def test_unknown_backend_refused() -> None:
    with pytest.raises(ConfigError):
        get_codec("bogus")  # type: ignore[arg-type]


# --- PNG reader (used only for the reference path) ---


def test_png_round_trip_and_refusals() -> None:
    rgb = np.arange(4 * 3 * 3, dtype=np.uint8).reshape(4, 3, 3)
    png = write_png_rgb8(rgb)
    np.testing.assert_array_equal(read_png(png, PxrLimits()), rgb)
    with pytest.raises(PxrRefused):
        write_png_rgb8(np.zeros((2, 2, 4), dtype=np.uint8))
    with pytest.raises(PxrRefused):
        read_png(png[:-6], PxrLimits())  # truncated final chunk
    with pytest.raises(PxrRefused):
        read_png(png[:8] + png[8:12], PxrLimits())  # chunk header cut short
    signature = png[:8]
    iend = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND"))
    with pytest.raises(PxrRefused):
        read_png(signature + iend, PxrLimits())  # first chunk is not IHDR


def _png_with_rows(rows: bytes, width: int = 1, height: int = 1) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(kind + data)
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", rows) + chunk(b"IEND", b"")


def test_png_unknown_filter_and_bad_stream() -> None:
    with pytest.raises(PxrRefused, match="filter"):
        read_png(_png_with_rows(zlib.compress(b"\x07\x01\x02\x03")), PxrLimits())
    with pytest.raises(PxrRefused):
        read_png(_png_with_rows(b"not zlib data"), PxrLimits())


def test_png_paeth_filter() -> None:
    # Paeth (4) row: with no row above, Paeth predicts from the left neighbour.
    raw = b"\x04" + bytes([10, 20, 30, 5, 5, 5])
    out = read_png(_png_with_rows(zlib.compress(raw), width=2), PxrLimits())
    assert out[0].tolist() == [[10, 20, 30], [15, 25, 35]]


# --- sidecar schema and the acoustic profile ---


@pytest.fixture(scope="module")
def converted(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    out = tmp_path_factory.mktemp("pxr")
    record = convert(SIGNALS / "tone-1000hz-1s.wav", out, config_from_dict({}, out))
    assert record.pxr_path and record.sidecar_path
    return Path(record.pxr_path), Path(record.sidecar_path)


def test_sidecar_schema_refusals(converted: tuple[Path, Path]) -> None:
    _, side = converted
    good = json.loads(side.read_text(encoding="utf-8"))
    with pytest.raises(SidecarRefused, match="JSON object"):
        parse_sidecar(b"[1, 2]")
    with pytest.raises(SidecarRefused, match="non-finite"):
        parse_sidecar(b'{"x": NaN}')
    with_list = {**good, "notes": ["C:/Users/someone/audio.wav"]}
    with pytest.raises(SidecarRefused):
        parse_sidecar(json.dumps(with_list).encode())
    no_sha = {**good, "feature_config": {"config_id": good["feature_config"]["config_id"]}}
    with pytest.raises(SidecarRefused):
        parse_sidecar(json.dumps(no_sha).encode())


def test_acoustic_reader_paths(converted: tuple[Path, Path], tmp_path: Path) -> None:
    pxr, side = converted
    unknown = read_acoustic_pxr(pxr, None, PxrLimits())
    assert isinstance(unknown, TimingUnknownMatrix) and unknown.timing_unknown
    with pytest.raises(SidecarRefused):
        read_acoustic_pxr(pxr, tmp_path / "missing.meta.json", PxrLimits())
    from pare.features import REFERENCE_CONFIG

    timed = read_acoustic_pxr(pxr, side, PxrLimits(), feature_config=REFERENCE_CONFIG)
    assert isinstance(timed, DecodedPxrMatrix)
    with pytest.raises(TypeError):
        DecodedPxrMatrix(timed.gray, timed.timing, timed.sidecar, timed.pxr_sha256)


def test_acoustic_profile_refuses_non_gray_rgba() -> None:
    from pare.pxr.native.writer import encode_pxr

    rgba = encode_pxr(np.zeros((80, 2, 4), dtype=np.uint8))
    with pytest.raises(PxrRefused):
        decode_acoustic_document(rgba, PxrLimits())


def test_native_conformance_states(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    check = acoustic_module.native_conformance.__wrapped__
    monkeypatch.setattr(acoustic_module, "_REPO", tmp_path)
    assert check() == "blocked"
    golden = tmp_path / "fixtures" / "pxr-golden"
    golden.mkdir(parents=True)
    (golden / "provenance.json").write_text("{}", encoding="utf-8")
    assert check() == "unverified"
    codec = tmp_path / "artifacts" / "codec"
    codec.mkdir(parents=True)
    (codec / "differential.jsonl").write_text('{"encode_byte_identical": true}\n', encoding="utf-8")
    assert check() == "unverified"  # too few rows to count as verified
