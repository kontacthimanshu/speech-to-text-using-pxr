"""CorpusStore: records as canonical JSON under ``<data_root>/corpus`` (atomic writes)."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
from numpy.typing import NDArray

from pare.audio import load_wav_bytes, normalize
from pare.audio.encode import pcm16_wav_bytes
from pare.config.limits import Limits
from pare.corpus.records import CorpusSample, sample_bytes
from pare.corpus.rights import RightsRecord
from pare.corpus.voices import VoiceProfile
from pare.errors import CorpusRefused
from pare.provenance.canonical_json import canonical_json
from pare.provenance.retention import is_deleted
from pare.provenance.store import ContentStore

if TYPE_CHECKING:
    from pare.corpus.manifest import GenerationManifest

ROOT = "corpus"


def recording_id_for(wav_sha256: str) -> str:
    return "rec_" + wav_sha256.removeprefix("sha256:")[:26]


class CorpusStore:
    def __init__(self, data_root: Path | str) -> None:
        self.data_root = Path(data_root)
        self.files = ContentStore(self.data_root)
        self.lock = threading.RLock()

    # -- generic -----------------------------------------------------------------------------
    def _put_json(self, rel: str, obj: Any) -> None:
        with self.lock:
            self.files.put(f"{ROOT}/{rel}", canonical_json(obj), force=True)

    def _get_json(self, rel: str) -> Any:
        return json.loads(self.files.read(f"{ROOT}/{rel}").decode("utf-8"))

    def _exists(self, rel: str) -> bool:
        return self.files.exists(f"{ROOT}/{rel}")

    def _names(self, folder: str) -> list[str]:
        base = self.data_root / ROOT / folder
        return sorted(p.stem for p in base.glob("*.json")) if base.is_dir() else []

    # -- samples -----------------------------------------------------------------------------
    def put_sample(self, sample: CorpusSample) -> None:
        with self.lock:
            self.files.put(
                f"{ROOT}/samples/{sample.sample_id}.json", sample_bytes(sample), force=True
            )

    def put_sample_bytes(self, sample_id: str, data: bytes) -> None:
        with self.lock:
            self.files.put(f"{ROOT}/samples/{sample_id}.json", data, force=True)

    def has_sample(self, sample_id: str) -> bool:
        return self._exists(f"samples/{sample_id}.json")

    def sample_bytes(self, sample_id: str) -> bytes:
        return self.files.read(f"{ROOT}/samples/{sample_id}.json")

    def get_sample(self, sample_id: str) -> CorpusSample:
        if not self.has_sample(sample_id):
            raise CorpusRefused(
                "E-CORPUS-STATE",
                "unknown sample",
                field="sample_id",
                found=sample_id,
                required="a registered sample",
            )
        return CorpusSample.model_validate_json(self.sample_bytes(sample_id))

    def samples(self) -> Iterator[CorpusSample]:
        for sample_id in self._names("samples"):
            yield self.get_sample(sample_id)

    # -- audio -------------------------------------------------------------------------------
    def put_audio(self, wav: bytes) -> str:
        sha = ContentStore.hash_bytes(wav)
        rel = f"{ROOT}/audio/{sha.removeprefix('sha256:')}.wav"
        with self.lock:
            if not (self.files.exists(rel) and self.files.read(rel) == wav):
                self.files.put(rel, wav, force=True)
        return sha

    def audio_path(self, sha: str) -> Path:
        return self.files.path(f"{ROOT}/audio/{sha.removeprefix('sha256:')}.wav")

    def read_audio(self, sha: str) -> bytes:
        return self.audio_path(sha).read_bytes()

    def audio_verifies(self, sha: str) -> bool:
        path = self.audio_path(sha)
        return path.is_file() and ContentStore.hash_bytes(path.read_bytes()) == sha

    def describe_audio(self, wav: bytes, limits: Limits | None = None) -> dict[str, Any]:
        """Checksums, recording id and audio parameters of WAV bytes (validates the audio)."""
        raw = load_wav_bytes(wav, limits or Limits())
        norm = normalize(raw)
        info = raw.info
        return {
            "recording_id": recording_id_for(raw.wav_sha256),
            "checksums": {"wav": raw.wav_sha256, "pcm16": norm.pcm16_sha256},
            "audio_params": {
                "sample_rate_hz": info.sample_rate_hz,
                "channels": info.channels,
                "bits_per_sample": info.bits_per_sample,
                "duration_s": f"{info.duration:.6f}",
            },
        }

    def register_audio(self, sample: CorpusSample, wav: bytes) -> CorpusSample:
        """Store ``wav`` and the sample with its checksums/recording id/audio params filled in."""
        described = self.describe_audio(wav)
        final = CorpusSample.model_validate({**sample.model_dump(), **described})
        self.put_audio(wav)
        self.put_sample(final)
        return final

    def register_audio_sample(
        self, sample: CorpusSample, samples: NDArray[np.floating], rate: int = 16000
    ) -> CorpusSample:
        return self.register_audio(sample, pcm16_wav_bytes(samples, rate))

    def is_deleted(self, sha: str) -> bool:
        return is_deleted(sha, self.files)

    # -- runs / partial files ----------------------------------------------------------------
    def put_run(self, run: Any) -> None:
        self._put_json(f"runs/{run.run_id}.json", run.to_dict())

    def get_run_record(self, run_id: str) -> dict[str, Any]:
        """The stored generation-run JSON (parsed by ``pare.corpus.runner.load_run``)."""
        if not self._exists(f"runs/{run_id}.json"):
            raise CorpusRefused(
                "E-CORPUS-STATE",
                "unknown run",
                field="run_id",
                found=run_id,
                required="an existing run id",
            )
        record: dict[str, Any] = self._get_json(f"runs/{run_id}.json")
        return record

    def run_ids(self) -> list[str]:
        return self._names("runs")

    def partial_path(self, item_key: str) -> Path:
        return self.data_root / ROOT / "tmp" / f"{item_key.removeprefix('sha256:')}.part"

    def clear_partials(self) -> int:
        folder = self.data_root / ROOT / "tmp"
        removed = 0
        for path in folder.glob("*.part") if folder.is_dir() else []:
            path.unlink()
            removed += 1
        return removed

    # -- splits / frozen manifests -----------------------------------------------------------
    def put_split(self, split: Any) -> None:
        self._put_json(f"splits/{split.split_id}.json", split.model_dump(mode="json"))

    def split_exists(self, split_id: str) -> bool:
        return self._exists(f"splits/{split_id}.json")

    def get_split(self, split_id: str) -> Any:
        from pare.corpus.splits import CorpusSplit

        if not self.split_exists(split_id):
            raise CorpusRefused(
                "E-CORPUS-STATE",
                "unknown split",
                field="split_id",
                found=split_id,
                required="an existing split id",
            )
        return CorpusSplit.model_validate(self._get_json(f"splits/{split_id}.json"))

    def splits(self) -> list[str]:
        return self._names("splits")

    def frozen_path(self, split_id: str) -> Path:
        return self.files.path(f"{ROOT}/frozen/{split_id}.json")

    # -- rights, voices, manifests, families ---------------------------------------------------
    def put_rights(self, rights: RightsRecord) -> None:
        self._put_json(f"rights/{rights.rights_id}.json", rights.model_dump(mode="json"))

    def get_rights(self, rights_id: str | None) -> RightsRecord | None:
        if not rights_id or not self._exists(f"rights/{rights_id}.json"):
            return None
        return RightsRecord.model_validate(self._get_json(f"rights/{rights_id}.json"))

    def put_voice(self, voice: VoiceProfile) -> None:
        name = voice.voice_id.replace(":", "__").replace("#", "_").replace("+", "_")
        self._put_json(f"voices/{name}.json", voice.model_dump(mode="json"))

    def voices(self) -> list[VoiceProfile]:
        return [
            VoiceProfile.model_validate(self._get_json(f"voices/{n}.json"))
            for n in self._names("voices")
        ]

    def put_manifest(self, manifest: GenerationManifest) -> None:
        self._put_json(f"manifests/{manifest.manifest_id}.json", manifest.model_dump(mode="json"))

    def manifests(self) -> list[dict[str, Any]]:
        return [self._get_json(f"manifests/{n}.json") for n in self._names("manifests")]

    def put_families(self, data: Any) -> None:
        self._put_json("duplicate-families.json", data)

    def relative_files(self, folder: str) -> list[str]:
        base = self.data_root / ROOT / folder
        if not base.is_dir():
            return []
        return sorted(
            p.relative_to(self.data_root / ROOT).as_posix() for p in base.rglob("*") if p.is_file()
        )
