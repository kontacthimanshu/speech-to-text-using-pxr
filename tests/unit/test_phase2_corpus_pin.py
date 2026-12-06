"""T060 - the committed Phase 2 corpus pin and the gate's bundle check (contracts/gate-phase2.md).

The bundle itself is git-ignored (``corpus-bundles/``); the pin records its ``bundle.json`` digest
and the frozen split hash, so the gate restores exactly the corpus the results were measured on,
and reports BLOCKED, never a silent substitute, when the bundle is missing or different."""

from __future__ import annotations

import re
import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from pare.corpus.exporter import export_bundle
from pare.corpus.registry import CorpusStore
from pare.corpus.rights import load_rights
from pare.evaluation.phase2 import _restore, load_pin
from pare.provenance.hashing import sha256_file

ROOT = Path(__file__).resolve().parents[2]
PIN = ROOT / "benchmarks" / "phase2-corpus.toml"
FIXTURE_PIN = ROOT / "tests" / "gate" / "fixtures" / "phase2" / "pin.toml"
HASH = re.compile(r"^sha256:[0-9a-f]{64}$")


def test_committed_pin_declares_the_formal_corpus() -> None:
    pin = load_pin(PIN, ROOT)
    assert pin.label == "formal"
    assert pin.data_root is None
    assert pin.bundle == ROOT / "corpus-bundles" / "phase2-v3"
    assert pin.bundle_sha256 is not None and HASH.match(pin.bundle_sha256)
    assert HASH.match(pin.split_frozen_sha256)
    assert pin.split_id == "phase2-v3"  # v1 failed its audit (compromised); v2 superseded
    assert pin.vocabulary == "phase2-v1"
    assert pin.matcher == "pare-dtw-slope2-v1"
    assert set(pin.conditions) == {"clean", "white10db", "bg10db"}
    assert "corpus-bundles" in (ROOT / ".gitignore").read_text(encoding="utf-8")


def test_phase2_gate_names_the_committed_pin() -> None:
    gate = (ROOT / "configs" / "gates" / "phase2.toml").read_text(encoding="utf-8")
    assert 'corpus_pin = "benchmarks/phase2-corpus.toml"' in gate


@pytest.fixture(scope="module")
def bundle(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A real bundle, exported from the committed recognition fixture corpus."""
    fixture = load_pin(FIXTURE_PIN, ROOT)
    assert fixture.data_root is not None
    base = tmp_path_factory.mktemp("bundle")
    shutil.copytree(fixture.data_root, base / "store")
    store = CorpusStore(base / "store")
    store.put_rights(load_rights(ROOT / "configs" / "rights" / "fake-tones.toml"))
    out = base / "phase2-fixture"
    made = export_bundle(store, out, split_id=fixture.split_id)
    assert made.excluded == []
    return out


def _bundle_pin(bundle: Path, digest: str | None) -> object:
    return replace(load_pin(FIXTURE_PIN, ROOT), data_root=None, bundle=bundle, bundle_sha256=digest)


def test_matching_bundle_is_restored(bundle: Path, tmp_path: Path) -> None:
    pin = _bundle_pin(bundle, sha256_file(bundle / "bundle.json"))
    assert _restore(pin, tmp_path / "store") is None  # type: ignore[arg-type]
    store = CorpusStore(tmp_path / "store")
    assert sum(1 for _ in store.samples()) > 0


def test_digest_mismatch_blocks(bundle: Path, tmp_path: Path) -> None:
    pin = _bundle_pin(bundle, "sha256:" + "0" * 64)
    reason = _restore(pin, tmp_path / "store")  # type: ignore[arg-type]
    assert reason is not None and "digest mismatch" in reason


def test_missing_bundle_blocks(tmp_path: Path) -> None:
    pin = _bundle_pin(tmp_path / "absent", "sha256:" + "0" * 64)
    reason = _restore(pin, tmp_path / "store")  # type: ignore[arg-type]
    assert reason is not None and "bundle missing" in reason


def test_tampered_bundle_file_is_refused(bundle: Path, tmp_path: Path) -> None:
    copy = tmp_path / "copy"
    shutil.copytree(bundle, copy)
    audio = next((copy / "audio").glob("*.wav"))
    data = bytearray(audio.read_bytes())
    data[-1] ^= 0xFF
    audio.write_bytes(bytes(data))
    pin = _bundle_pin(copy, sha256_file(copy / "bundle.json"))
    reason = _restore(pin, tmp_path / "store")  # type: ignore[arg-type]
    assert reason is not None and "refused" in reason


@pytest.mark.skipif(
    not (ROOT / "corpus-bundles" / "phase2-v3" / "bundle.json").is_file(),
    reason="the formal bundle is git-ignored; present only where it was restored",
)
def test_restored_formal_bundle_matches_the_pin() -> None:
    pin = load_pin(PIN, ROOT)
    assert pin.bundle is not None
    assert sha256_file(pin.bundle / "bundle.json") == pin.bundle_sha256
