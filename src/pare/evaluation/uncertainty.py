"""Exact binomial (Clopper-Pearson) intervals for rate criteria (SC-075, research R-019)."""

from __future__ import annotations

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
