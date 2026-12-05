"""Shared test configuration for PARE (tasks T005).

* Hypothesis profiles ``ci`` (derandomised, 200 examples) and ``nightly`` (5 000 examples),
  selected with ``HYPOTHESIS_PROFILE``.
* Tests marked ``reference`` / ``piper`` / ``espeak`` / ``network`` are reported as **BLOCKED**
  (skipped with a ``BLOCKED:`` reason and a recorded user property) when the tool is missing. They
  never silently pass; the gate harness counts a skipped mandatory test as BLOCKED.
* ``file_access_recorder`` records every ``open`` during a test via an audit hook.
* BLAS/OpenMP threads are pinned to 1 for determinism and stable timing.
"""

from __future__ import annotations

import os

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_var, "1")

import shutil  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402
from collections.abc import Iterator  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

import pytest  # noqa: E402
from hypothesis import HealthCheck, settings  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent

settings.register_profile(
    "ci",
    derandomize=True,
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.register_profile("nightly", max_examples=5000, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))


def cssimg_cli_path() -> Path | None:
    """The built reference CLI, or None when the toolchain/build is absent."""
    base = REPO_ROOT / "external" / "cssimg" / "src" / "Cssimg.Cli" / "bin" / "Release" / "net10.0"
    for name in ("Cssimg.Cli.exe", "Cssimg.Cli"):
        candidate = base / name
        if candidate.is_file():
            return candidate
    dll = base / "Cssimg.Cli.dll"
    if dll.is_file() and shutil.which("dotnet"):
        return dll
    return None


_TOOL_PROBES: dict[str, tuple[str, Any]] = {
    "reference": ("pinned cssimg reference CLI not built", lambda: cssimg_cli_path() is not None),
    "piper": ("Piper TTS executable not found on PATH", lambda: shutil.which("piper") is not None),
    "espeak": (
        "eSpeak NG executable not found on PATH",
        lambda: shutil.which("espeak-ng") is not None,
    ),
    "network": (
        "network tests disabled (set PARE_ALLOW_NETWORK=1)",
        lambda: os.environ.get("PARE_ALLOW_NETWORK") == "1",
    ),
}


def pytest_runtest_setup(item: pytest.Item) -> None:
    for marker, (reason, available) in _TOOL_PROBES.items():
        if item.get_closest_marker(marker) is not None and not available():
            item.user_properties.append(("blocked", reason))
            pytest.skip(f"BLOCKED: {reason}")


def pytest_configure(config: pytest.Config) -> None:
    # Network tests may open sockets only when explicitly allowed.
    if os.environ.get("PARE_ALLOW_NETWORK") == "1":
        config.option.disable_socket = False


class FileAccessRecorder:
    """Collects file paths opened while ``active`` (audit hooks cannot be removed once added)."""

    def __init__(self) -> None:
        self.paths: list[str] = []
        self.active = False
        self._lock = threading.Lock()

    def record(self, event: str, args: tuple[Any, ...]) -> None:
        if not self.active or event != "open" or not args:
            return
        path = args[0]
        if isinstance(path, (str, bytes, os.PathLike)):
            with self._lock:
                self.paths.append(os.fsdecode(path))

    def opened_suffixes(self) -> set[str]:
        return {Path(p).suffix.lower() for p in self.paths}


_RECORDER = FileAccessRecorder()
sys.addaudithook(_RECORDER.record)


@pytest.fixture
def file_access_recorder() -> Iterator[FileAccessRecorder]:
    _RECORDER.paths = []
    _RECORDER.active = True
    try:
        yield _RECORDER
    finally:
        _RECORDER.active = False


@pytest.fixture
def tmp_store(tmp_path: Path) -> Path:
    """A temporary data root for ContentStore / CorpusStore based tests."""
    root = tmp_path / "data"
    root.mkdir()
    return root


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture
def make_sidecar_input() -> Any:
    """Factory for a valid ``SidecarInput`` describing an ``80 x n_frames`` matrix (T042/T043)."""

    def build(n_frames: int, *, duration: str | None = None) -> Any:
        from decimal import Decimal

        from pare.features import REFERENCE_CONFIG, TimingMap
        from pare.pxr.acoustic import Lineage, SidecarInput
        from pare.quantize import QuantizationStats

        samples = 400 + (n_frames - 1) * 160
        timing = TimingMap(
            sample_rate_hz=16000,
            hop_length=160,
            win_length=400,
            n_frames=n_frames,
            original_duration_s=Decimal(duration or f"{samples / 16000:.6f}"),
            padded_samples_at_end=0,
        )
        stats = QuantizationStats(
            in_range_count=80 * n_frames,
            below_floor_count=0,
            above_ceiling_count=0,
            max_abs_error_normalized=0.0,
            mean_abs_error_db=0.0,
        )
        lineage = Lineage(
            recording_id="rec_test",
            wav_sha256="sha256:" + "1" * 64,
            pcm16_sha256="sha256:" + "2" * 64,
            float_features_sha256="sha256:" + "3" * 64,
            pare_version="0.1.0",
            git_revision="test",
            env_fingerprint_id="sha256:" + "4" * 64,
        )
        return SidecarInput(
            feature_config=REFERENCE_CONFIG, timing=timing, quantization=stats, lineage=lineage
        )

    return build


@pytest.fixture
def make_config(tmp_path: Path) -> Any:
    """Factory for a ``ProjectConfig`` rooted in ``tmp_path`` (data under ``tmp_path/data``)."""

    def build(**sections: Any) -> Any:
        from pare.config.loader import config_from_dict

        raw: dict[str, Any] = {"paths": {"data_root": "data", "cache_root": "data/cache"}}
        for key, value in sections.items():
            raw[key] = dict(value)
        return config_from_dict(raw, tmp_path)

    return build


# --- corpus factory (US2) -------------------------------------------------------------------------

DEMO_MANIFEST = REPO_ROOT / "configs" / "corpus" / "demo-fake.manifest.toml"
SMALL_TARGETS = ("w-yes", "w-no", "pc-cvc-ch-ih-p", "s-young-ship", "pc-unsupported-initial-ng")


def small_manifest_dict(**overrides: Any) -> dict[str, Any]:
    """The demo manifest cut down to five targets (fake voices only, never formal evidence)."""
    import tomllib

    raw: dict[str, Any] = tomllib.loads(DEMO_MANIFEST.read_text(encoding="utf-8"))
    raw["targets"] = [t for t in raw["targets"] if t["target_id"] in SMALL_TARGETS]
    raw["execution"]["concurrency"] = 1
    raw["execution"]["max_requests_per_s"] = 1000  # tests do not wait for real-time pacing
    raw.update(overrides)
    return raw


@pytest.fixture
def small_manifest() -> Any:
    from pare.corpus.manifest import manifest_from_dict

    return manifest_from_dict(small_manifest_dict())


@pytest.fixture
def fake_corpus(tmp_path: Path, small_manifest: Any) -> Any:
    """A CorpusStore populated by FakeProvider from the small demo manifest."""
    from pare.corpus import Budget, CorpusStore, FakeProvider, generate, plan

    store = CorpusStore(tmp_path / "data")
    run = generate(
        plan(small_manifest),
        FakeProvider(),
        store,
        budget=Budget(max_requests=500),
        cache_root=tmp_path / "cache",
    )
    assert run.status == "completed", run.status
    store.put_manifest(small_manifest)
    return store


def write_speech_commands_layout(root: Path, words: dict[str, list[str]]) -> Path:
    """Synthetic directory in the Speech Commands layout ``<word>/<speaker>_nohash_<n>.wav``.

    Tones only: exercises the importer's parser and rights handling. The real CC BY 4.0 subset is
    acquired by the maintainer step T074.
    """
    import numpy as np

    from pare.tools.make_signal_fixtures import write_wav

    for word, speakers in words.items():
        folder = root / word
        folder.mkdir(parents=True, exist_ok=True)
        for n, speaker in enumerate(speakers):
            t = np.arange(16000) / 16000
            freq = 200 + 37 * (len(word) + n) + 11 * int(speaker[:2], 16)
            write_wav(
                folder / f"{speaker}_nohash_{n}.wav", 0.3 * np.sin(2 * np.pi * freq * t), 16000
            )
    return root


@pytest.fixture
def make_speech_commands() -> Any:
    return write_speech_commands_layout


@pytest.fixture
def small_manifest_raw() -> Any:
    return small_manifest_dict


@pytest.fixture
def make_sample() -> Any:
    """Build an accepted synthetic CorpusSample carrying every FR-017 field (audio added later)."""
    from pare.corpus.records import AugmentationLineage, CorpusSample

    def build(sample_id: str, text: str, identity_group: str, **extra: Any) -> Any:
        fields: dict[str, Any] = {
            "schema_version": 1,
            "sample_id": sample_id,
            "recording_id": "rec_pending",
            "intended_text": text,
            "normalized_text": text,
            "expected_phones": ["Y", "EH", "S"] if text == "yes" else None,
            "pronunciation_variants": [["Y", "EH", "S"]] if text == "yes" else [],
            "voice_id": f"fake:{identity_group}",
            "identity_group": identity_group,
            "provider": "fake",
            "provider_model": "fake-tones",
            "provider_version": "fake/1",
            "synthesis_settings": {"request": {"text": text}, "engine_args": []},
            "seed": None,
            "source_type": "synthetic",
            "language": "en-US",
            "accent": "en-US",
            "augmentation_lineage": AugmentationLineage(
                parent_sample_id=None, family_id=f"fam_{sample_id}", ops=[]
            ),
            "audio_params": {
                "sample_rate_hz": 16000,
                "channels": 1,
                "bits_per_sample": 16,
                "duration_s": "0",
            },
            "checksums": {"wav": "sha256:pending", "pcm16": "sha256:pending"},
            "rights_ref": "rights_fake_tones",
            "split": "unassigned",
            "duplicate_family_id": None,
            "quality_disposition": "accepted",
            "timings": [],
            "target_id": f"w-{text}",
            "target_kind": "word",
            "context_type": "bare",
        }
        fields.update(extra)
        return CorpusSample(**fields)

    return build
