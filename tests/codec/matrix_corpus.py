"""Shared randomized matrix corpus for codec round-trip and differential suites (SC-101)."""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np

SEED = 20261205
COUNT = 1000


def random_matrices(count: int = COUNT) -> Iterator[tuple[int, np.ndarray]]:
    """Seeded, reproducible corpus: widths 1-4096 (log-uniform), heights 1-96, gray and RGB,
    uniform / sparse / runs / few-colour value distributions."""
    rng = np.random.Generator(np.random.PCG64(SEED))
    for index in range(count):
        width = int(np.exp(rng.uniform(0.0, np.log(4096.0))))
        width = min(max(width, 1), 4096)
        height = int(rng.integers(1, 97))
        if index == 0:
            width, height = 4096, 1
        kind = index % 4
        shape = (height, width)
        if kind == 0:
            values = rng.integers(0, 256, shape)
        elif kind == 1:
            values = np.where(rng.random(shape) < 0.05, rng.integers(0, 256, shape), 0)
        elif kind == 2:
            lengths = rng.integers(1, 64, size=height * width)
            flat = np.repeat(rng.integers(0, 256, lengths.size), lengths)[: height * width]
            values = flat.reshape(shape)
        else:
            values = rng.choice(rng.integers(0, 256, 12), size=shape)
        if index % 5 == 4:
            rgb = np.stack(
                [values, (values * 7) % 256, rng.integers(0, 256, shape) if kind == 0 else values],
                axis=2,
            )
        else:
            rgb = np.repeat(values[:, :, None], 3, axis=2)
        yield index, rgb.astype(np.uint8)
