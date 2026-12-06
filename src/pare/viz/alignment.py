"""DTW alignment figure: local-cost matrix in grayscale with the path overlaid (display only)."""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from pare.provenance.store import atomic_write
from pare.viz.render import RenderInfo

PathLike = str | os.PathLike[str]
ALIGNMENT_LABEL = "DTW local cost (Euclidean, grayscale) and path - display only"


def cost_matrix(query: NDArray[np.floating], template: NDArray[np.floating]) -> NDArray[np.float64]:
    """``cost[i, j]`` = Euclidean distance between query frame ``i`` and template frame ``j``."""
    diff = np.asarray(query, np.float64)[:, None, :] - np.asarray(template, np.float64)[None]
    out: NDArray[np.float64] = np.sqrt(np.sum(diff * diff, axis=2))
    return out


def render_alignment(
    query: NDArray[np.floating],
    template: NDArray[np.floating],
    path: Sequence[tuple[int, int]],
    out: PathLike,
    *,
    title: str = "",
) -> RenderInfo:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cost = cost_matrix(query, template)
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.imshow(cost.T, origin="lower", aspect="auto", cmap="gray_r", interpolation="nearest")
    ax.plot([i for i, _ in path], [j for _, j in path], color="red", linewidth=1.2)
    ax.set_xlabel("query frame (trimmed span)")
    ax.set_ylabel("template frame (trimmed span)")
    ax.set_title(f"{title}\n{ALIGNMENT_LABEL}" if title else ALIGNMENT_LABEL, fontsize=8)
    fig.tight_layout()
    target = Path(out)
    with atomic_write(target) as handle:
        fig.savefig(handle, format="png", dpi=100)
    plt.close(fig)
    return RenderInfo(panels=["alignment"], labels=[ALIGNMENT_LABEL])
