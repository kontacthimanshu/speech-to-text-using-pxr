"""Acoustic PXR artifacts of corpus samples (increment 002).

Each accepted sample's stored WAV is converted once with the Phase 1 pipeline
(:func:`pare.pipeline.convert.convert`), and the published files are kept next to the corpus:

``<data_root>/corpus/pxr/<wav-hex>.pxr``, ``<wav-hex>.pxr.meta.json`` and ``<wav-hex>.logmel.npy``.

The dictionary builder, the trial runner and the primary recognition path read only the ``.pxr``
and its sidecar. The ``.logmel.npy`` is read only by the declared float log-Mel baseline.
"""

from __future__ import annotations

from pathlib import Path

from pare.config.schemas import ProjectConfig
from pare.corpus.records import CorpusSample
from pare.corpus.registry import ROOT, CorpusStore
from pare.errors import CorpusRefused
from pare.features.config import AcousticFeatureConfig
from pare.pxr.acoustic import DecodedPxrMatrix, read_acoustic_pxr, sidecar_path_for
from pare.pxr.port import PxrLimits

FOLDER = "pxr"


class CorpusPxr:
    def __init__(self, data_root: Path | str) -> None:
        self.root = Path(data_root) / ROOT / FOLDER

    @staticmethod
    def _hex(sample: CorpusSample) -> str:
        sha = sample.checksums.get("wav")
        if not sha:
            raise CorpusRefused(
                "E-CORPUS-STATE",
                "sample has no WAV checksum",
                field="checksums.wav",
                found=sample.sample_id,
                required="an accepted sample",
            )
        return sha.removeprefix("sha256:")

    def pxr_path(self, sample: CorpusSample) -> Path:
        return self.root / f"{self._hex(sample)}.pxr"

    def sidecar_path(self, sample: CorpusSample) -> Path:
        return sidecar_path_for(self.pxr_path(sample))

    def npy_path(self, sample: CorpusSample) -> Path:
        return self.root / f"{self._hex(sample)}.logmel.npy"

    def has(self, sample: CorpusSample) -> bool:
        return self.pxr_path(sample).is_file() and self.sidecar_path(sample).is_file()

    def ensure(self, sample: CorpusSample, store: CorpusStore, cfg: ProjectConfig) -> Path:
        """Convert the sample's stored WAV unless its PXR already exists; returns the PXR path."""
        if self.has(sample):
            return self.pxr_path(sample)
        from pare.pipeline.convert import convert

        sha = sample.checksums["wav"]
        if not store.audio_verifies(sha):
            raise CorpusRefused(
                "E-CORPUS-STATE",
                "stored audio missing or corrupt; cannot convert",
                field="checksums.wav",
                found=sample.sample_id,
                required="verified corpus audio",
            )
        self.root.mkdir(parents=True, exist_ok=True)
        convert(store.audio_path(sha), self.root, cfg, force=True)
        return self.pxr_path(sample)

    def read(
        self,
        sample: CorpusSample,
        limits: PxrLimits | None = None,
        *,
        feature_config: AcousticFeatureConfig | None = None,
    ) -> DecodedPxrMatrix:
        """Decode the sample's PXR with its sidecar (opens exactly those two files)."""
        if not self.has(sample):
            raise CorpusRefused(
                "E-CORPUS-STATE",
                "sample has no converted PXR; run `pare corpus to-pxr` first",
                field="sample_id",
                found=sample.sample_id,
                required=f"{ROOT}/{FOLDER}/<wav-hex>.pxr + sidecar",
            )
        decoded = read_acoustic_pxr(
            self.pxr_path(sample),
            self.sidecar_path(sample),
            limits or PxrLimits(),
            feature_config=feature_config,
        )
        if not isinstance(decoded, DecodedPxrMatrix):  # a sidecar was given
            raise RuntimeError(f"{self.pxr_path(sample)} decoded without its sidecar")
        return decoded


def _convert_one(args: tuple[str, str, str]) -> str:
    data_root, sample_id, cfg_json = args
    store = CorpusStore(data_root)
    cfg = ProjectConfig.model_validate_json(cfg_json)
    CorpusPxr(data_root).ensure(store.get_sample(sample_id), store, cfg)
    return sample_id


def convert_split(
    store: CorpusStore, cfg: ProjectConfig, split_id: str, *, jobs: int = 1
) -> dict[str, int]:
    """Convert every sample of a frozen split (all roles) that has no PXR yet.

    Conversion is the Phase 1 pipeline with round-trip verification; existing PXRs are kept, so
    the call is resumable. Returns ``{"converted": n, "present": m}``.
    """
    from concurrent.futures import ProcessPoolExecutor

    from pare.corpus.freeze import load_frozen

    frozen = load_frozen(split_id, store)
    pxr = CorpusPxr(store.data_root)
    ids = sorted({e["sample_id"] for entries in frozen.roles.values() for e in entries})
    todo = [i for i in ids if not pxr.has(store.get_sample(i))]
    pxr.root.mkdir(parents=True, exist_ok=True)
    if jobs <= 1:
        for sample_id in todo:
            pxr.ensure(store.get_sample(sample_id), store, cfg)
    else:
        work = [(str(store.data_root), i, cfg.model_dump_json()) for i in todo]
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            for _ in pool.map(_convert_one, work, chunksize=16):
                pass
    return {"converted": len(todo), "present": len(ids) - len(todo)}
