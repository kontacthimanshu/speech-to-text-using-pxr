"""Gate definition and evidence report models (contracts/gate-report.md, FR-055..FR-060).

The overall status is computed, never asserted: FAIL > BLOCKED > PASS over every criterion except
owner-approval criteria, which are always ``PENDING_OWNER`` and listed in ``awaiting_owner``. Tool
output can never carry an owner approval (FR-060): those fields only accept ``null``.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pare.errors import ConfigError
from pare.evaluation.uncertainty import Uncertainty
from pare.provenance.hashing import sha256_bytes

Op = Literal["==", "<=", ">=", "<", ">"]
CriterionStatus = Literal["PASS", "FAIL", "BLOCKED", "PENDING_OWNER"]
OverallStatus = Literal["PASS", "FAIL", "BLOCKED"]
Scalar = bool | int | float


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GateCheck(_Strict):
    """An additional threshold a criterion must also meet (e.g. SC-070 coverage figures)."""

    metric: str
    op: Op
    threshold: Scalar
    tolerance: float = 0.0
    min_denominator: int = 0


class GateCriterion(_Strict):
    id: str
    requirements: list[str] = Field(default_factory=list)
    description: str = ""
    evidence: str
    metric: str | None = None
    op: Op | None = None
    threshold: Scalar | None = None
    tolerance: float = 0.0
    min_denominator: int = 0
    requires: list[str] = Field(default_factory=list)
    owner_approval: bool = False
    additional: list[GateCheck] = Field(default_factory=list)

    @model_validator(mode="after")
    def _complete(self) -> GateCriterion:
        if not self.owner_approval and (
            self.metric is None or self.op is None or self.threshold is None
        ):
            raise ValueError(f"{self.id}: metric, op and threshold are required")
        return self

    def checks(self) -> list[GateCheck]:
        if self.owner_approval:
            return []
        if self.metric is None or self.op is None or self.threshold is None:
            raise ValueError(f"{self.id}: metric, op and threshold are required")
        primary = GateCheck(
            metric=self.metric,
            op=self.op,
            threshold=self.threshold,
            tolerance=self.tolerance,
            min_denominator=self.min_denominator,
        )
        return [primary, *self.additional]


class GateDefinition(_Strict):
    schema_version: Literal[1] = 1
    gate_id: str
    gate_version: str
    phase: int
    spec_ref: str
    criteria: list[GateCriterion]

    @model_validator(mode="after")
    def _unique(self) -> GateDefinition:
        ids = [c.id for c in self.criteria]
        if len(ids) != len(set(ids)):
            raise ValueError("criterion ids must be unique")
        return self


def load_gate(path: Path | str) -> tuple[GateDefinition, str]:
    """Parse a gate definition and return it with the SHA-256 of the file's exact bytes."""
    source = Path(path)
    try:
        raw = source.read_bytes()
        gate = GateDefinition.model_validate(tomllib.loads(raw.decode("utf-8")))
    except (OSError, ValueError) as exc:
        raise ConfigError(
            "E-GATE-CONFIG",
            f"invalid gate definition: {exc}",
            field="--gate-config",
            found=source.name,
            required="configs/gates/<phase>.toml (contracts/gate-report.md section 1)",
        ) from exc
    return gate, sha256_bytes(raw)


class Threshold(_Strict):
    op: Op
    value: Scalar


class CheckResult(_Strict):
    metric: str
    status: Literal["PASS", "FAIL", "BLOCKED"]
    observed: Scalar | None = None
    numerator: int | None = None
    denominator: int | None = None
    threshold: Threshold
    reason: str | None = None


class CriterionResult(_Strict):
    id: str
    requirements: list[str]
    status: CriterionStatus
    owner_approval: bool = False
    metric: str | None = None
    observed: Scalar | None = None
    numerator: int | None = None
    denominator: int | None = None
    threshold: Threshold | None = None
    uncertainty: Uncertainty | None = None
    evidence: list[str] = Field(default_factory=list)
    checks: list[CheckResult] = Field(default_factory=list)
    reason: str | None = None

    @model_validator(mode="after")
    def _owner_only(self) -> CriterionResult:
        if self.status == "PENDING_OWNER" and not self.owner_approval:
            raise ValueError(f"{self.id}: PENDING_OWNER is only valid for owner_approval criteria")
        if self.owner_approval and self.status != "PENDING_OWNER":
            raise ValueError(f"{self.id}: owner approval criteria are never set by tooling")
        return self


def overall_status(criteria: list[CriterionResult]) -> tuple[OverallStatus, list[str]]:
    decided = [c.status for c in criteria if c.status != "PENDING_OWNER"]
    awaiting = [c.id for c in criteria if c.status == "PENDING_OWNER"]
    if "FAIL" in decided:
        return "FAIL", awaiting
    if "BLOCKED" in decided:
        return "BLOCKED", awaiting
    return "PASS", awaiting


class Revision(_Strict):
    git: str | None
    dirty: bool | None
    cssimg_commit: str | None


class NamedHash(_Strict):
    id: str
    sha256: str


class TestsSummary(_Strict):
    collected: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    xfail: int = 0
    blocked: int = 0


class CoverageSummary(_Strict):
    core_line: float | None = None
    core_branch: float | None = None
    project_line: float | None = None


class OwnerApproval(_Strict):
    """Always null in tool output (FR-060): only the owner records approval, outside the tool."""

    approved_by: None = None
    date: None = None
    decision: None = None


class EvidenceReport(_Strict):
    schema_version: Literal[1] = 1
    phase: int
    gate_id: str
    gate_version: str
    gate_sha256: str
    status: OverallStatus
    awaiting_owner: list[str]
    generated_at: str
    revision: Revision
    environment: dict[str, Any]
    manifests: list[NamedHash]
    feature_config: NamedHash
    criteria: list[CriterionResult]
    baselines: dict[str, Any] = Field(default_factory=dict)
    resources: dict[str, Any] = Field(default_factory=dict)
    tests: TestsSummary = Field(default_factory=TestsSummary)
    coverage: CoverageSummary = Field(default_factory=CoverageSummary)
    known_weaknesses: list[str] = Field(default_factory=list)
    failures: list[dict[str, Any]] = Field(default_factory=list)
    owner_approval: OwnerApproval = Field(default_factory=OwnerApproval)

    @model_validator(mode="after")
    def _consistent(self) -> EvidenceReport:
        status, awaiting = overall_status(self.criteria)
        if (self.status, self.awaiting_owner) != (status, awaiting):
            raise ValueError(f"status {self.status} contradicts the criteria (expected {status})")
        if not str(self.environment.get("env_fingerprint_id", "")).startswith("sha256:"):
            raise ValueError("environment.env_fingerprint_id is required")
        return self


def export_schema() -> dict[str, Any]:
    schema = EvidenceReport.model_json_schema()
    schema["$id"] = "https://pare.local/schemas/gate-report.schema.json"
    schema["title"] = "PARE gate evidence report (schema_version 1)"
    return schema
