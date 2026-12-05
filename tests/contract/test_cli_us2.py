"""T090 - `pare corpus ...` verbs, JSON shapes and exit codes (contracts/cli.md)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from pare.cli.main import main

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "configs" / "corpus" / "demo-fake.manifest.toml"
SMOKE = ROOT / "configs" / "corpus" / "smoke-words.manifest.toml"


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    code = main(["--json", *argv])
    out = capsys.readouterr().out.strip()
    assert out.count("\n") == 0, out
    return code, json.loads(out)


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "pare.toml").write_text(
        '[paths]\ndata_root = "data"\ncache_root = "data/cache"\n', encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _small_manifest(project: Path, small_manifest_raw: Any) -> Path:
    path = project / "small.manifest.json"  # manifests may be TOML or JSON
    path.write_text(json.dumps(small_manifest_raw()), encoding="utf-8")
    return path


def test_plan(capsys: pytest.CaptureFixture[str], project: Path, small_manifest_raw: Any) -> None:
    code, payload = run(capsys, "corpus", "plan", str(DEMO), "--out", "plan.json")
    assert code == 0 and payload["items"] > 0
    assert payload["manifest_sha256"].startswith("sha256:")
    assert payload["unsupported_contexts"][0]["target_id"] == "pc-unsupported-initial-ng"
    assert json.loads((project / "plan.json").read_text(encoding="utf-8"))["plan_sha256"]
    code, payload = run(capsys, "corpus", "plan", str(SMOKE))  # Piper voices approved 2026-12-05
    assert code == 0 and payload["items"] > 0
    raw = small_manifest_raw()
    raw["voices"].append({"voice_id": "piper:not-a-registered-voice", "identity_group": "x"})
    unknown = project / "unknown-voice.manifest.json"
    unknown.write_text(json.dumps(raw), encoding="utf-8")
    code, payload = run(capsys, "corpus", "plan", str(unknown))
    assert code == 4 and payload["refusal"]["code"] == "E-MANIFEST-VOICE"


def test_generate_budget_resume_and_cache_only(
    capsys: pytest.CaptureFixture[str], project: Path, small_manifest_raw: Any
) -> None:
    manifest = _small_manifest(project, small_manifest_raw)
    code, payload = run(
        capsys, "corpus", "generate", str(manifest), "--provider", "fake", "--max-requests", "3"
    )
    assert code == 6 and payload["run"]["status"] == "budget_exhausted"
    run_id = payload["run"]["run_id"]
    code, payload = run(
        capsys, "corpus", "generate", str(manifest), "--provider", "fake", "--resume", run_id
    )
    assert code == 0 and payload["run"]["status"] == "completed"
    assert payload["run"]["run_id"] == run_id
    code, payload = run(capsys, "corpus", "generate", str(manifest), "--cache-only")
    assert code == 0 and payload["run"]["provider"] == "cached"


def test_import_validate_dedupe_coverage_split_freeze_audit_export(
    capsys: pytest.CaptureFixture[str],
    project: Path,
    small_manifest_raw: Any,
    make_speech_commands: Any,
) -> None:
    manifest = _small_manifest(project, small_manifest_raw)
    assert run(capsys, "corpus", "generate", str(manifest), "--provider", "fake")[0] == 0
    sc = make_speech_commands(project / "sc", {"yes": ["0a7c2a8d", "1b2c3d4e"], "no": ["2c3d4e5f"]})
    code, payload = run(
        capsys,
        "corpus",
        "import",
        str(sc),
        "--rights",
        str(ROOT / "configs" / "rights" / "speech-commands.toml"),
        "--kind",
        "human",
    )
    assert code == 0 and payload["imported"] == 3
    code, payload = run(capsys, "corpus", "dedupe", "--threshold-db", "1.0")
    assert code == 0 and "families" in payload and payload["threshold_db"] == 1.0
    code, payload = run(capsys, "corpus", "validate")
    assert code == 0 and payload["accepted"] > 0 and isinstance(payload["quarantined"], dict)
    code, payload = run(
        capsys, "corpus", "coverage", "--manifest", str(manifest), "--source", "all"
    )
    assert code == 0 and {"phonetic", "gaps", "unsupported_contexts", "human_vocabulary"} <= set(
        payload
    )
    code, payload = run(
        capsys,
        "corpus",
        "split",
        "--policy",
        str(ROOT / "configs" / "splits" / "phase1.toml"),
        "--id",
        "sp1",
    )
    assert code == 0 and payload["split_id"] == "sp1" and sum(payload["counts"].values()) > 0
    code, payload = run(capsys, "corpus", "freeze", "--split", "sp1")
    assert code == 0 and payload["frozen_sha256"].startswith("sha256:")
    code, payload = run(capsys, "corpus", "freeze", "--split", "sp1")
    assert code == 2 and payload["refusal"]["code"] == "E-SPLIT-FROZEN"
    code, payload = run(capsys, "corpus", "audit", "--frozen", "sp1")
    assert code in (0, 2) and set(payload["checks"]) == {
        "recording",
        "family",
        "speaker",
        "duplicate",
        "text_template",
    }
    code, payload = run(capsys, "corpus", "export", "--out", "bundle")
    assert code == 0 and payload["files"] > 0 and (project / "bundle" / "bundle.json").is_file()
    shutil.copytree(project / "bundle", project / "bundle2")
    (project / "data2").mkdir()
    code, _ = run(capsys, "corpus", "import", "--bundle", "bundle2")
    assert code == 0  # same store: identical records are accepted idempotently
    code, payload = run(
        capsys,
        "corpus",
        "audit",
        "--frozen",
        "sp1",
        "--mark-compromised",
        "--reason",
        "contract test",
    )
    assert payload["status"] in ("ok", "failed", "refused")
    assert (
        json.loads(
            (project / "data" / "corpus" / "splits" / "sp1.json").read_text(encoding="utf-8")
        )["status"]
        == "compromised"
    )


def test_network_fetch_refused_offline(capsys: pytest.CaptureFixture[str], project: Path) -> None:
    code, payload = run(capsys, "corpus", "fetch-speech-commands", "--out", "sc")
    assert code == 7 and payload["refusal"]["code"] == "E-NETWORK-DISABLED"


def test_bad_arguments(capsys: pytest.CaptureFixture[str], project: Path) -> None:
    code, payload = run(capsys, "corpus", "generate", str(DEMO), "--provider", "nope")
    assert code == 4 and payload["refusal"]["code"] == "E-ARGS"
