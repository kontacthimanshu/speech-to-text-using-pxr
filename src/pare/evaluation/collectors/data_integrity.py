"""SC-072 (Phase 1 portion): rights and voice records, fixture hashes, frozen-split integrity and
leakage, and presence of the licensed human fixture. A required but absent dataset is BLOCKED."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pare.corpus.freeze import load_frozen
from pare.corpus.leakage import leakage_audit
from pare.corpus.registry import CorpusStore
from pare.corpus.rights import load_rights_dir
from pare.corpus.voices import load_voices
from pare.errors import PareError
from pare.evaluation.collectors.base import CollectContext, Evidence, rate
from pare.provenance.hashing import sha256_bytes

NAME = "data_integrity"
HUMAN_FIXTURE = Path("human") / "speech-commands-subset"


def _golden_hashes(root: Path) -> tuple[int, int]:
    provenance = json.loads((root / "provenance.json").read_text(encoding="utf-8"))
    ok = total = 0
    for item in provenance["fixtures"]:
        for kind in ("pxr", "matrix"):
            total += 1
            path = root / item[kind]
            ok += path.is_file() and sha256_bytes(path.read_bytes()) == item[f"{kind}_sha256"]
    return ok, total


def collect(ctx: CollectContext) -> Evidence:
    checks: dict[str, bool] = {}
    notes: dict[str, Any] = {}
    configs = ctx.repo_root / "configs"
    try:
        rights = load_rights_dir(configs / "rights")
        voices = load_voices(configs / "voices")
        checks["rights_records_valid"] = True
        checks["voices_reference_known_rights"] = all(
            v.rights_ref in rights for v in voices.values()
        )
        notes["rights_pending"] = sorted(r for r, rec in rights.items() if not rec.approved)
    except PareError as exc:
        checks["rights_records_valid"] = False
        notes["rights_error"] = exc.code
    ok, total = _golden_hashes(ctx.fixtures / "pxr-golden")
    checks["golden_fixture_hashes"] = ok == total
    notes["golden_hashes"] = {"verified": ok, "total": total}
    store = CorpusStore(ctx.cfg.paths.data_root)
    audits = []
    for split_id in store.splits() if store.data_root.is_dir() else []:
        split = store.get_split(split_id)
        if split.status == "draft":
            continue
        try:
            audit = leakage_audit(load_frozen(split.split_id, store), store)
            audits.append(
                {"split_id": split.split_id, "status": split.status, "leakage_passed": audit.passed}
            )
        except PareError as exc:
            audits.append({"split_id": split.split_id, "status": split.status, "error": exc.code})
    checks["frozen_splits_verified"] = all(
        a.get("leakage_passed") or a["status"] == "compromised" for a in audits
    )
    notes["frozen_splits"] = audits
    human = ctx.fixtures / HUMAN_FIXTURE
    evidence = Evidence(
        collector=NAME,
        status="ok",
        metrics={"integrity_checks_rate": rate(sum(checks.values()), len(checks))},
        evidence=["configs/rights", "configs/voices", "fixtures/pxr-golden/provenance.json"],
        details={"checks": checks, **notes},
    )
    if not (human / "ATTRIBUTION.md").is_file():
        return evidence.model_copy(
            update={
                "status": "blocked",
                "reason": f"licensed human fixture fixtures/{HUMAN_FIXTURE.as_posix()} is absent "
                "(T074: one-time network fetch, see docs/provider-setup.md)",
            }
        )
    return evidence
