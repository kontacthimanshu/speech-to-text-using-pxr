"""T033 - DTW alignment figure (display only)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("matplotlib", reason="BLOCKED: optional extra 'viz' not installed")

from pare.viz.alignment import ALIGNMENT_LABEL, cost_matrix, render_alignment


def test_cost_matrix_is_euclidean() -> None:
    q = np.array([[0.0, 0.0], [3.0, 4.0]])
    t = np.array([[0.0, 0.0], [0.0, 4.0], [3.0, 0.0]])
    np.testing.assert_allclose(cost_matrix(q, t), [[0, 4, 3], [5, 3, 4]])


def test_render_writes_a_labelled_png(tmp_path: Path) -> None:
    rng = np.random.default_rng(0)
    q, t = rng.normal(size=(20, 4)), rng.normal(size=(24, 4))
    path = [(i, min(23, round(i * 23 / 19))) for i in range(20)]
    info = render_alignment(q, t, path, tmp_path / "a.png", title="house vs house/v1")
    assert (tmp_path / "a.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert ALIGNMENT_LABEL in info.labels
    assert "display only" in ALIGNMENT_LABEL
