"""Inspection figures (FR-010): exact decoded grayscale; colour maps are labelled display only.

Requires the optional extra ``viz`` (matplotlib, Agg backend). Nothing here writes back to data.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from pare.audio import load_wav, normalize
from pare.config.limits import Limits
from pare.features import REFERENCE_CONFIG, log_mel_db
from pare.provenance.store import atomic_write
from pare.pxr.acoustic import decode_acoustic_document
from pare.pxr.port import PxrLimits
from pare.quantize import to_gray

PathLike = str | os.PathLike[str]
Kind = Literal["waveform", "logmel", "pxr", "all"]
PXR_LABEL = "PXR decoded values (grayscale, exact)"
LOGMEL_LABEL = "log-Mel dB (colour map: display only)"
WAVE_LABEL = "waveform (normalised mono, 16 kHz)"


@dataclass
class RenderInfo:
    panels: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)


def pxr_panel_array(pxr: Path, limits: PxrLimits | None = None) -> NDArray[np.uint8]:
    """The exact values shown in the PXR panel (row 0 = highest band, as stored)."""
    gray = decode_acoustic_document(Path(pxr).read_bytes(), limits or PxrLimits())
    return np.ascontiguousarray(gray[::-1])


def render(
    source: PathLike,
    out: PathLike,
    *,
    kind: Kind = "all",
    pxr: PathLike | None = None,
    limits: Limits | None = None,
) -> RenderInfo:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    src = Path(source)
    is_pxr = src.suffix == ".pxr"
    wanted = ["waveform", "logmel", "pxr"] if kind == "all" else [kind]
    if is_pxr:
        wanted = [k for k in wanted if k == "pxr"]
    samples = None
    db = None
    if not is_pxr:
        samples = normalize(load_wav(src, limits or Limits())).samples
        db = log_mel_db(samples, REFERENCE_CONFIG).db
    if "pxr" in wanted:
        if is_pxr or pxr is not None:
            shown = pxr_panel_array(Path(pxr) if pxr is not None else src)
        else:
            if db is None:
                raise ValueError("a PXR panel needs the log-Mel matrix")
            gray, _ = to_gray(db, REFERENCE_CONFIG.quantization)
            shown = gray[::-1]
    info = RenderInfo()
    fig, axes = plt.subplots(len(wanted), 1, figsize=(10, 3 * len(wanted)), squeeze=False)
    for ax, panel in zip(axes[:, 0], wanted, strict=True):
        if panel == "waveform":
            if samples is None:
                raise ValueError("a waveform panel needs samples")
            ax.plot(np.arange(samples.size) / 16000.0, samples, linewidth=0.5, color="black")
            ax.set_xlabel("seconds")
            label = WAVE_LABEL
        elif panel == "logmel":
            if db is None:
                raise ValueError("a log-Mel panel needs the matrix")
            image = ax.imshow(
                db[::-1], aspect="auto", cmap="magma", vmin=-100, vmax=0, interpolation="nearest"
            )
            fig.colorbar(image, ax=ax, label="dB")
            label = LOGMEL_LABEL
        else:
            ax.imshow(shown, aspect="auto", cmap="gray", vmin=0, vmax=255, interpolation="nearest")
            label = PXR_LABEL
        ax.set_title(label)
        info.panels.append(panel)
        info.labels.append(label)
    fig.tight_layout()
    with atomic_write(Path(out)) as handle:
        fig.savefig(handle, format="png", dpi=100)
    plt.close(fig)
    return info
