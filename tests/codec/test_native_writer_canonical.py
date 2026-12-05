"""T037 - canonical native PXR1 writer (pxr-format.md §4-§5, cssimg D-008/D-009)."""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys

import numpy as np
import pytest

from pare.pxr import PxrLimits
from pare.pxr.native.cost import document_cost
from pare.pxr.native.decoder import decode_pxr
from pare.pxr.native.writer import encode_pxr


def gray(rows: list[list[int]]) -> np.ndarray:
    a = np.array(rows, dtype=np.uint8)
    return np.repeat(a[:, :, None], 3, axis=2)


def lines(doc: bytes) -> list[str]:
    return doc.decode().split("\n")


def test_uppercase_lf_no_trailing_newline() -> None:
    doc = encode_pxr(gray([[171, 205]]))
    assert doc == b"PXR1\n2,1\nRGB\nABABAB CDCDCD"
    assert b"\r" not in doc and not doc.endswith(b"\n")
    assert re.fullmatch(rb"[A-F0-9 \n*:@PXRGB,]+", doc.split(b"\n", 3)[3])


def test_readable_one_row_per_line_runs_end_at_row_boundary() -> None:
    m = gray([[9] * 8, [9] * 8, [10] * 8])  # two colours: a palette would not be smaller
    doc = encode_pxr(m, profile="readable")
    assert lines(doc)[3:] == ["*8:090909", "*8:090909", "*8:0A0A0A"]
    compact = encode_pxr(m, profile="compact")
    assert lines(compact)[3:] == ["*16:090909 *8:0A0A0A"]
    # one colour: palette line (9) + three "*8:@0" (15) = 24 < 27 literal bytes
    assert lines(encode_pxr(gray([[9] * 8] * 3)))[3:] == ["P:090909"] + ["*8:@0"] * 3
    np.testing.assert_array_equal(decode_pxr(compact, PxrLimits()), m)


def test_repetition_only_when_strictly_smaller() -> None:
    # literal 6 bytes: two spelled = 13, "*2:XXXXXX" = 9 -> RLE; reference "@0": two spelled = 5,
    # "*2:@0" = 5 -> tie -> spelled.
    assert lines(encode_pxr(gray([[1, 1]])))[3] == "*2:010101"
    doc = encode_pxr(gray([[0] * 5 + [128] * 2] * 10))
    assert "@1 @1" in doc.decode()
    assert "*2:@1" not in doc.decode()


def test_palette_only_when_strictly_smaller() -> None:
    no_palette = encode_pxr(gray([[1, 2, 3]]))
    assert b"P:" not in no_palette
    many = gray([[(i * 7) % 3 for i in range(60)]])
    doc = encode_pxr(many)
    assert lines(doc)[3].startswith("P:")
    assert len(doc) < len(encode_pxr(many, allow_palette=False))


def test_palette_order_frequency_then_rgba() -> None:
    m = gray([[5, 5, 5, 200, 200, 200, 7, 9, 3, 3] * 6])
    palette = lines(encode_pxr(m))[3]
    assert palette == "P:050505,C8C8C8,030303,070707,090909"


def test_integers_unpadded() -> None:
    doc = encode_pxr(gray([[4] * 100]))
    assert lines(doc)[1] == "100,1"
    assert lines(doc)[3] == "*100:040404"


def test_rgb_never_has_alpha() -> None:
    rng = np.random.Generator(np.random.PCG64(5))
    rgb = rng.integers(0, 256, (4, 5, 3), dtype=np.uint8)
    doc = encode_pxr(rgb)
    assert lines(doc)[2] == "RGB"
    assert all(len(tok) == 6 for tok in " ".join(lines(doc)[3:]).split() if tok[0] not in "*@P")


@pytest.mark.parametrize("seed", range(12))
@pytest.mark.parametrize("profile", ["readable", "compact"])
def test_cost_model_equals_output_length(seed: int, profile: str) -> None:
    rng = np.random.Generator(np.random.PCG64(seed))
    h, w = int(rng.integers(1, 12)), int(rng.integers(1, 40))
    levels = int(rng.integers(1, 6)) if seed % 2 else 256
    m = gray(rng.integers(0, levels, (h, w)).tolist())
    doc = encode_pxr(m, profile=profile)  # type: ignore[arg-type]
    assert document_cost(m, profile) == len(doc)  # type: ignore[arg-type]
    np.testing.assert_array_equal(decode_pxr(doc, PxrLimits()), m)


def test_independent_of_hash_seed() -> None:
    code = (
        "import hashlib, numpy as np\n"
        "from pare.pxr.native.writer import encode_pxr\n"
        "r = np.random.Generator(np.random.PCG64(11))\n"
        "m = np.repeat(r.integers(0, 9, (30, 50)).astype(np.uint8)[:, :, None], 3, axis=2)\n"
        "print(hashlib.sha256(encode_pxr(m)).hexdigest())\n"
    )
    digests = set()
    for seed in ("0", "12345"):
        env = {**os.environ, "PYTHONHASHSEED": seed}
        out = subprocess.run(
            [sys.executable, "-c", code],
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=120,
        )
        digests.add(out.stdout.strip())
    assert len(digests) == 1
    assert len(next(iter(digests))) == len(hashlib.sha256().hexdigest())
