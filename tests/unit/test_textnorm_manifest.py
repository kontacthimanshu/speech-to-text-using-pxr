"""T076 - pare-textnorm-v1 and generation manifest validation (contracts/corpus-manifest.md §1)."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

import pytest

from pare.corpus.manifest import load_manifest, manifest_from_dict
from pare.corpus.textnorm import TEXTNORM_ID, normalize_text
from pare.corpus.voices import load_voices
from pare.errors import ConfigError

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "configs" / "corpus" / "demo-fake.manifest.toml"
SMOKE = ROOT / "configs" / "corpus" / "smoke-words.manifest.toml"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Yes", "yes"),
        ("  Say   YES\tagain! ", "say yes again"),
        ("don't", "don't"),
        ("Don’t stop.", "don't stop"),
        ("café", "café"),  # NFC
        ("The young ship sang a very cheap song.", "the young ship sang a very cheap song"),
        ("[[Nap]]", "nap"),
        ("well-known, (really)?", "wellknown really"),
    ],
)
def test_textnorm(raw: str, expected: str) -> None:
    assert normalize_text(raw) == expected
    assert TEXTNORM_ID == "pare-textnorm-v1"


def _demo() -> dict[str, Any]:
    return tomllib.loads(DEMO.read_text(encoding="utf-8"))


def test_demo_manifest_loads_and_hash_is_stable() -> None:
    a, b = load_manifest(DEMO), load_manifest(DEMO)
    assert a.manifest_sha256 == b.manifest_sha256 and a.manifest_sha256.startswith("sha256:")
    assert a.targets[0].normalized_text == "yes"
    changed = _demo()
    changed["manifest_version"] = "1.0.1"
    assert manifest_from_dict(changed).manifest_sha256 != a.manifest_sha256


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda d: d.update(unexpected=1), "E-MANIFEST-INVALID"),
        (lambda d: d["targets"][0].update(colour="red"), "E-MANIFEST-INVALID"),
        (lambda d: d["execution"].update(concurrency=9), "E-MANIFEST-INVALID"),
        (lambda d: d.pop("budget"), "E-MANIFEST-INVALID"),
        (lambda d: d["targets"][0].update(expected_phones=["Y", "XX", "S"]), "E-MANIFEST-PHONE"),
        (
            lambda d: d["voices"].append({"voice_id": "fake:nobody", "identity_group": "x"}),
            "E-MANIFEST-VOICE",
        ),
    ],
)
def test_manifest_rejections(mutate: Any, code: str) -> None:
    raw = _demo()
    mutate(raw)
    with pytest.raises(ConfigError) as info:
        manifest_from_dict(raw)
    assert info.value.code == code


def test_unapproved_voices_refused() -> None:
    # A voice whose rights are still "pending" may not generate (FR-020).
    pending = {
        k: v.model_copy(update={"rights_status": "pending"}) if v.provider == "piper" else v
        for k, v in load_voices().items()
    }
    with pytest.raises(ConfigError) as info:
        load_manifest(SMOKE, voices=pending)
    assert info.value.code == "E-MANIFEST-VOICE"
    assert "piper" in str(info.value.found)
    # The same manifest validates structurally when approval is not enforced (planning preview).
    manifest = load_manifest(SMOKE, require_approved=False)
    assert len(manifest.voices) == 4
    assert any(t.expect_unsupported for t in manifest.targets)
