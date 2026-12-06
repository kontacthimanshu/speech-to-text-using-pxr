"""Phase gate runner (FR-055..FR-060, contracts/gate-report.md).

``run_gate`` hashes the versioned gate definition, optionally runs the test suite into JUnit XML
and coverage JSON in a fresh output directory, invokes the evidence collectors named by the
criteria (or loads precomputed collector outputs from ``evidence_dir``), evaluates every threshold
and writes ``gate-report.json`` and ``gate-report.md``. It never sets an owner approval.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess  # nosec B404
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pare.config.loader import config_from_dict
from pare.config.schemas import ProjectConfig
from pare.errors import ConfigError
from pare.evaluation.collectors import COLLECTORS, CollectContext, Evidence, MetricValue
from pare.evaluation.render_md import render_markdown
from pare.evaluation.report_schema import (
    CheckResult,
    CoverageSummary,
    CriterionResult,
    EvidenceReport,
    GateCheck,
    GateCriterion,
    GateDefinition,
    NamedHash,
    OverallStatus,
    Revision,
    TestsSummary,
    Threshold,
    load_gate,
    overall_status,
)
from pare.evaluation.uncertainty import clopper_pearson
from pare.features import REFERENCE_CONFIG
from pare.provenance.canonical_json import canonical_json
from pare.provenance.env import environment_fingerprint
from pare.provenance.git import git_revision
from pare.provenance.hashing import sha256_file
from pare.provenance.store import write_bytes_atomic
from pare.pxr.reference import CSSIMG_COMMIT, locate_cli

EXIT_CODES = {"PASS": 0, "FAIL": 10, "BLOCKED": 11}  # nosec B105
REPO_ROOT = Path(__file__).resolve().parents[3]


def default_gate_config(phase: int, repo_root: Path) -> Path:
    path = repo_root / "configs" / "gates" / f"phase{phase}.toml"
    if not path.is_file():
        raise ConfigError(
            "E-GATE-CONFIG",
            f"no gate definition for phase {phase}",
            field="--phase",
            found=str(phase),
            required=f"configs/gates/phase{phase}.toml",
        )
    return path


def detect_capabilities() -> dict[str, bool]:
    return {
        "reference_codec": locate_cli() is not None,
        "piper": shutil.which("piper") is not None,
        "espeak_ng": shutil.which("espeak-ng") is not None,
    }


def load_evidence_dir(directory: Path) -> dict[str, Evidence]:
    """Precomputed collector outputs (``<collector>.json``), e.g. synthetic harness fixtures."""
    out = {}
    for path in sorted(Path(directory).glob("*.json")):
        if path.name == "capabilities.json":
            continue
        evidence = Evidence.model_validate_json(path.read_text(encoding="utf-8"))
        out[evidence.collector] = evidence
    return out


def _compare(observed: Any, op: str, threshold: Any, tolerance: float) -> bool:
    if isinstance(threshold, bool) or isinstance(observed, bool):
        return op == "==" and observed is threshold
    value, limit = float(observed), float(threshold)
    return {
        "==": abs(value - limit) <= tolerance,
        "<=": value <= limit + tolerance,
        ">=": value >= limit - tolerance,
        "<": value < limit + tolerance,
        ">": value > limit - tolerance,
    }[op]


def _check(check: GateCheck, metric: MetricValue | None) -> CheckResult:
    threshold = Threshold(op=check.op, value=check.threshold)
    base: dict[str, Any] = {"metric": check.metric, "threshold": threshold}
    if metric is None:
        return CheckResult(**base, status="BLOCKED", reason="metric not reported by collector")
    base.update(
        observed=metric.observed, numerator=metric.numerator, denominator=metric.denominator
    )
    if metric.status == "blocked" or metric.observed is None:
        return CheckResult(**base, status="BLOCKED", reason=metric.reason or "not measured")
    if metric.skipped_mandatory:
        return CheckResult(
            **base,
            status="BLOCKED",
            reason=f"{metric.skipped_mandatory} mandatory tests skipped (BLOCKED)",
        )
    if check.min_denominator and (metric.denominator or 0) < check.min_denominator:
        return CheckResult(
            **base,
            status="FAIL",
            reason=(f"denominator {metric.denominator} < min_denominator {check.min_denominator}"),
        )
    ok = _compare(metric.observed, check.op, check.threshold, check.tolerance)
    return CheckResult(
        **base,
        status="PASS" if ok else "FAIL",
        reason=None if ok else f"observed {metric.observed} fails {check.op} {check.threshold}",
    )


def evaluate_criterion(
    criterion: GateCriterion, evidence: Evidence | None, capabilities: dict[str, bool]
) -> CriterionResult:
    common: dict[str, Any] = {"id": criterion.id, "requirements": criterion.requirements}
    if criterion.owner_approval:
        return CriterionResult(
            **common,
            status="PENDING_OWNER",
            owner_approval=True,
            reason="awaiting explicit project-owner approval (FR-060)",
        )
    if criterion.op is None or criterion.threshold is None:
        raise ConfigError("E-GATE-CONFIG", f"{criterion.id}: op and threshold are required")
    threshold = Threshold(op=criterion.op, value=criterion.threshold)
    common.update(metric=criterion.metric, threshold=threshold)
    unmet = [r for r in criterion.requires if not capabilities.get(r, False)]
    if evidence is None:
        return CriterionResult(
            **common, status="BLOCKED", reason=f"no evidence from collector '{criterion.evidence}'"
        )
    common["evidence"] = evidence.evidence
    if unmet:
        return CriterionResult(
            **common, status="BLOCKED", reason=f"requires unavailable: {', '.join(unmet)}"
        )
    if evidence.status == "blocked":
        return CriterionResult(**common, status="BLOCKED", reason=evidence.reason)
    checks = [_check(c, evidence.metrics.get(c.metric)) for c in criterion.checks()]
    primary = checks[0]
    statuses = [c.status for c in checks]
    status = "FAIL" if "FAIL" in statuses else "BLOCKED" if "BLOCKED" in statuses else "PASS"
    reasons = [f"{c.metric}: {c.reason}" for c in checks if c.reason]
    uncertainty = None
    if (
        primary.numerator is not None
        and primary.denominator
        and 0 <= primary.numerator <= primary.denominator
    ):
        uncertainty = clopper_pearson(primary.numerator, primary.denominator)
    return CriterionResult(
        **common,
        status=status,
        observed=primary.observed,
        numerator=primary.numerator,
        denominator=primary.denominator,
        uncertainty=uncertainty,
        checks=checks if len(checks) > 1 else [],
        reason="; ".join(reasons) or None,
    )


def _non_gating(result: CriterionResult) -> CriterionResult:
    """INFO keeps the measurement; the status it would have had is stated in the reason."""
    reason = f"non-gating (would be {result.status})" + (
        f"; {result.reason}" if result.reason else ""
    )
    return result.model_copy(update={"status": "INFO", "reason": reason})


def evaluate(
    gate: GateDefinition, evidence: dict[str, Evidence], capabilities: dict[str, bool]
) -> list[CriterionResult]:
    out = []
    for c in gate.criteria:
        result = evaluate_criterion(c, evidence.get(c.evidence), capabilities)
        out.append(result if c.gating or c.owner_approval else _non_gating(result))
    return out


def _git_dirty(root: Path) -> bool | None:
    git = shutil.which("git")
    if git is None:
        return None
    try:
        done = subprocess.run(  # nosec B603
            [git, "status", "--porcelain"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return bool(done.stdout.strip()) if done.returncode == 0 else None


def run_tests(out_dir: Path, repo_root: Path, marker: str) -> tuple[Path, Path]:
    """Run pytest (with coverage) into ``out_dir``; returns (junit.xml, coverage.json)."""
    junit, cov_data, cov_json = (
        out_dir / "junit.xml",
        out_dir / ".coverage",
        out_dir / "coverage.json",
    )
    env_cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-m",
        marker,
        "-q",
        "-p",
        "no:cacheprovider",
        f"--junitxml={junit}",
        "--cov=pare",
        "--cov-branch",
        "--cov-report=",
    ]
    env = {**os.environ, "COVERAGE_FILE": str(cov_data)}
    subprocess.run(env_cmd, cwd=repo_root, env=env, check=False, timeout=7200)  # nosec B603
    subprocess.run(  # nosec B603
        [sys.executable, "-m", "coverage", "json", "-o", str(cov_json)],
        cwd=repo_root,
        env=env,
        check=False,
        timeout=600,
    )
    return junit, cov_json


def _write_evidence(out_dir: Path, evidence: dict[str, Evidence]) -> None:
    for name, item in evidence.items():
        write_bytes_atomic(
            out_dir / "evidence" / f"{name}.json",
            canonical_json(item.model_dump(mode="json")),
            force=True,
        )


def run_gate(
    phase: int,
    *,
    gate_config: Path | None = None,
    out_dir: Path,
    repo_root: Path | None = None,
    cfg: ProjectConfig | None = None,
    evidence_dir: Path | None = None,
    capabilities: dict[str, bool] | None = None,
    with_tests: bool = False,
    test_marker: str = "not network",
    junit: Path | None = None,
    coverage: Path | None = None,
    collect_missing: bool = False,
) -> EvidenceReport:
    """Evaluate the gate. ``evidence_dir`` supplies precomputed collector outputs; with
    ``collect_missing`` the collectors it does not cover still run (harness tests)."""
    root = repo_root or REPO_ROOT
    gate, gate_sha = load_gate(gate_config or default_gate_config(phase, root), root)
    if gate.phase != phase:
        raise ConfigError(
            "E-GATE-CONFIG",
            "gate definition is for another phase",
            field="--phase",
            found=str(phase),
            required=str(gate.phase),
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    caps = detect_capabilities()
    if evidence_dir is not None:
        caps_file = evidence_dir / "capabilities.json"
        if caps_file.is_file():
            caps.update(json.loads(caps_file.read_text(encoding="utf-8")))
    caps.update(capabilities or {})
    if with_tests:
        junit, coverage = run_tests(out_dir, root, test_marker)
    config = cfg or config_from_dict({}, root)
    evidence = load_evidence_dir(evidence_dir) if evidence_dir is not None else {}
    if evidence_dir is None or collect_missing:
        ctx = CollectContext(
            root, out_dir / "work", config, caps, junit, coverage, inputs=dict(gate.inputs)
        )
        names = sorted({c.evidence for c in gate.criteria if not c.owner_approval} - set(evidence))
        timings = {}
        for name in names:
            collector = COLLECTORS.get(name)
            if collector is None:
                continue
            start = time.perf_counter()
            evidence[name] = collector(ctx)
            timings[name] = round(time.perf_counter() - start, 3)
        if evidence_dir is None:
            for extra in ("resources", "baselines", "tests_summary"):
                if extra not in evidence and extra in COLLECTORS:
                    evidence[extra] = COLLECTORS[extra](ctx)
    _write_evidence(out_dir, evidence)
    criteria = evaluate(gate, evidence, caps)
    status, awaiting = overall_status(criteria)
    report = _assemble(gate, gate_sha, phase, criteria, status, awaiting, evidence, root)
    write_bytes_atomic(
        out_dir / "gate-report.json",
        (json.dumps(report.model_dump(mode="json"), indent=2, sort_keys=True) + "\n").encode(
            "utf-8"
        ),
        force=True,
    )
    write_bytes_atomic(
        out_dir / "gate-report.md", render_markdown(report).encode("utf-8"), force=True
    )
    return report


def _assemble(
    gate: GateDefinition,
    gate_sha: str,
    phase: int,
    criteria: list[CriterionResult],
    status: OverallStatus,
    awaiting: list[str],
    evidence: dict[str, Evidence],
    root: Path,
) -> EvidenceReport:
    fingerprint = environment_fingerprint(root)
    manifests = []
    for rel in (
        "fixtures/signals/expected.json",
        "fixtures/wav-malformed/manifest.json",
        "fixtures/pxr-golden/provenance.json",
        "configs/corpus/smoke-words.manifest.toml",
    ):
        path = root / rel
        if path.is_file():
            manifests.append(NamedHash(id=rel, sha256=sha256_file(path)))
    feature = NamedHash(
        id=REFERENCE_CONFIG.config_id,
        sha256=REFERENCE_CONFIG.sha256,
    )
    tests = TestsSummary()
    if "tests_summary" in evidence and evidence["tests_summary"].status == "ok":
        d = evidence["tests_summary"].details
        tests = TestsSummary(**{k: d[k] for k in TestsSummary.model_fields})
    cov = CoverageSummary()
    if "coverage" in evidence and "coverage" in evidence["coverage"].details:
        d = evidence["coverage"].details["coverage"]
        cov = CoverageSummary(
            core_line=d["core_line"], core_branch=d["core_branch"], project_line=d["project_line"]
        )
    resources = evidence["resources"].details if "resources" in evidence else {}
    baselines = evidence["baselines"].details.get("totals", {}) if "baselines" in evidence else {}
    weaknesses = [w for e in evidence.values() for w in e.weaknesses]
    weaknesses += [
        f"{c.id} {c.status}: {c.reason}" for c in criteria if c.status in ("FAIL", "BLOCKED")
    ]
    failures = [
        {"id": c.id, "status": c.status, "reason": c.reason} for c in criteria if c.status == "FAIL"
    ]
    return EvidenceReport(
        phase=phase,
        gate_id=gate.gate_id,
        gate_version=gate.gate_version,
        gate_sha256=gate_sha,
        status=status,
        awaiting_owner=awaiting,
        generated_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        revision=Revision(
            git=git_revision(root),
            dirty=_git_dirty(root),
            cssimg_commit=fingerprint.cssimg_commit or CSSIMG_COMMIT,
        ),
        environment={
            "env_fingerprint_id": fingerprint.env_id,
            **fingerprint.model_dump(mode="json"),
        },
        manifests=manifests,
        feature_config=feature,
        criteria=criteria,
        baselines=baselines,
        resources={k: v for k, v in resources.items() if k != "sizes"},
        tests=tests,
        coverage=cov,
        known_weaknesses=weaknesses,
        failures=failures,
        phase2=phase2_sections(evidence),
    )


def phase2_sections(evidence: dict[str, Evidence]) -> dict[str, Any]:
    """The Phase 2 report sections, from the Phase 2 collectors' details (empty for Phase 1)."""

    def details(name: str) -> dict[str, Any]:
        item = evidence.get(name)
        return item.details if item is not None and item.status == "ok" else {}

    def metric(name: str, key: str) -> Any:
        item = evidence.get(name)
        m = item.metrics.get(key) if item is not None else None
        return m.model_dump(mode="json") if m is not None else None

    acc, rej, rob = details("recognition_accuracy"), details("rejection"), details("robustness")
    rep = details("representation_comparison")
    if not (acc or rej or rob or rep):
        return {}
    figures = sorted(
        f
        for name in (
            "recognition_accuracy",
            "rejection",
            "representation_comparison",
            "dictionary_reproducibility",
            "recognition_trace",
        )
        if name in evidence
        for f in evidence[name].evidence
    )
    return {
        "corpus": acc.get("pin"),
        "human_coverage": {
            "cohort_speakers_covering": acc.get("cohort_speakers_covering", []),
            "cohort_gaps": acc.get("cohort_gaps", {}),
            "supplementary_per_word": acc.get("human_supplementary_per_word", {}),
            "synthetic_voices_covering": acc.get("synthetic_voices_covering", []),
        },
        "top_confusions": acc.get("top_confusions", []),
        "per_speaker": acc.get("per_speaker", []),
        "rejection": {
            "rule": rej.get("rule"),
            "operating_point": rej.get("operating_point"),
            "unknown_by_source": rej.get("unknown_by_source"),
        },
        "noise": {
            k: metric("robustness", k)
            for k in sorted(evidence["robustness"].metrics)
            if k.startswith("top1_synthetic_")
        }
        if "robustness" in evidence
        else {},
        "representations": (rep.get("table") or {}).get("rows", []),
        "representation_names": (rep.get("table") or {}).get("representations", []),
        "figures": figures,
    }


def exit_code(report: EvidenceReport) -> int:
    return EXIT_CODES[report.status]
