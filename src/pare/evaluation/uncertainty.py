"""Intervals for rate criteria: exact binomial (Clopper-Pearson, SC-075, R-019), Wilson, and the
speaker-cluster bootstrap used by Phase 2 evaluation (data-model §7, 2,000 resamples, seed 0)."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
from pydantic import BaseModel, ConfigDict
from scipy.stats import beta

SMALL_SAMPLE_N = 30


class Uncertainty(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    method: str
    low: float
    high: float
    small_sample: bool


def clopper_pearson(x: int, n: int, confidence: float = 0.95) -> Uncertainty:
    """Two-sided exact interval for ``x`` successes in ``n`` trials; flags ``n < 30``."""
    if n <= 0 or not 0 <= x <= n:
        raise ValueError(f"need 0 <= x <= n and n > 0 (x={x}, n={n})")
    alpha = 1.0 - confidence
    low = 0.0 if x == 0 else float(beta.ppf(alpha / 2, x, n - x + 1))
    high = 1.0 if x == n else float(beta.ppf(1 - alpha / 2, x + 1, n - x))
    return Uncertainty(
        method=f"clopper_pearson_{round(confidence * 100)}",
        low=round(low, 6),
        high=round(high, 6),
        small_sample=n < SMALL_SAMPLE_N,
    )


Z95 = 1.959963984540054


def wilson(x: int, n: int, z: float = Z95) -> tuple[float, float]:
    """Wilson score interval: ``(p + z²/2n ± z·sqrt(p(1-p)/n + z²/4n²)) / (1 + z²/n)``."""
    if n <= 0 or not 0 <= x <= n:
        raise ValueError(f"need 0 <= x <= n and n > 0 (x={x}, n={n})")
    p = x / n
    denom = 1.0 + z * z / n
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round(max(0.0, (centre - half) / denom), 6), round(min(1.0, (centre + half) / denom), 6)


def cluster_bootstrap(
    clusters: Sequence[tuple[int, int]], *, resamples: int = 2000, seed: int = 0
) -> tuple[float, float] | None:
    """Percentile 95% interval of ``sum(x) / sum(n)`` resampling clusters (speakers) with
    replacement. ``clusters`` holds ``(successes, trials)`` per speaker. ``None`` with one cluster
    or none (no between-speaker variation to resample)."""
    data = np.asarray([c for c in clusters if c[1] > 0], dtype=np.float64)
    if data.shape[0] < 2:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, data.shape[0], size=(resamples, data.shape[0]))
    num = data[idx, 0].sum(axis=1)
    den = data[idx, 1].sum(axis=1)
    rates = num / den
    low, high = np.quantile(rates, [0.025, 0.975])
    return round(float(low), 6), round(float(high), 6)
