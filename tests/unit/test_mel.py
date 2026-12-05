"""T032 - HTK Mel filterbank (research R-005)."""

from __future__ import annotations

import itertools
import math

import numpy as np
import pytest

from pare.features import REFERENCE_CONFIG, hz_to_mel, mel_filterbank, mel_to_hz


def test_htk_formula() -> None:
    assert hz_to_mel(700.0) == pytest.approx(2595 * math.log10(2), rel=1e-15)
    assert mel_to_hz(hz_to_mel(1234.5)) == pytest.approx(1234.5, rel=1e-12)


def test_filterbank_shape_and_unit_peak_triangles() -> None:
    fb = mel_filterbank(REFERENCE_CONFIG)
    assert fb.shape == (80, 257)
    assert np.all(fb >= 0)
    assert np.all(fb.max(axis=1) <= 1.0 + 1e-12)
    assert np.all(fb.sum(axis=1) > 0)


def test_centres_increasing_and_zero_outside_triangle() -> None:
    fb = mel_filterbank(REFERENCE_CONFIG)
    freqs = np.arange(257) * 16000 / 512
    edges = [mel_to_hz(hz_to_mel(8000.0) * i / 81) for i in range(82)]
    centres = [float(freqs[int(np.argmax(row))]) for row in fb]
    assert all(b >= a for a, b in itertools.pairwise(centres))
    assert edges[1:-1] == sorted(edges[1:-1])
    for m, row in enumerate(fb):
        outside = (freqs <= edges[m]) | (freqs >= edges[m + 2])
        assert np.all(row[outside] == 0.0), m


def test_filter_weights_are_htk_triangles() -> None:
    fb = mel_filterbank(REFERENCE_CONFIG)
    freqs = np.arange(257) * 16000 / 512
    edges = [mel_to_hz(hz_to_mel(8000.0) * i / 81) for i in range(82)]
    m = 40
    left, centre, right = edges[m], edges[m + 1], edges[m + 2]
    expected = np.maximum(
        0.0, np.minimum((freqs - left) / (centre - left), (right - freqs) / (right - centre))
    )
    np.testing.assert_allclose(fb[m], expected, atol=1e-12)
