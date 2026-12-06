"""Evidence collector plumbing: what a collector returns and the shared, lazily computed context.

A collector measures one evidence family and returns numerators, denominators and observed values
- or ``blocked`` with a reason when a prerequisite is missing. Collectors never decide PASS/FAIL;
the gate evaluator compares their figures with the versioned thresholds.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from pare.config.schemas import ProjectConfig
from pare.errors import PareError
from pare.guards.file_audit import CODE_SUFFIXES as CODE_SUFFIXES
from pare.guards.file_audit import data_files_opened as data_files_opened
from pare.pipeline import ConversionRecord, convert


class MetricValue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    observed: bool | int | float | None = None
    numerator: int | None = None
    denominator: int | None = None
    skipped_mandatory: int = 0
    status: Literal["ok", "blocked"] = "ok"
    reason: str | None = None


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    collector: str
    status: Literal["ok", "blocked"]
    reason: str | None = None
    metrics: dict[str, MetricValue] = Field(default_factory=dict)
    evidence: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)
    weaknesses: list[str] = Field(default_factory=list)


def blocked(collector: str, reason: str, **details: Any) -> Evidence:
    return Evidence(collector=collector, status="blocked", reason=reason, details=details)


def rate(numerator: int, denominator: int) -> MetricValue:
    return MetricValue(
        observed=numerator / denominator if denominator else 0.0,
        numerator=numerator,
        denominator=denominator,
    )


@dataclass
class Conversion:
    name: str
    wav: Path
    record: ConversionRecord | None
    code: str | None
    elapsed_s: float


@dataclass
class CollectContext:
    repo_root: Path
    work_dir: Path
    cfg: ProjectConfig
    capabilities: dict[str, bool]
    junit_path: Path | None = None
    coverage_path: Path | None = None
    #: The gate definition's ``inputs`` (repo-relative paths, e.g. ``corpus_pin``).
    inputs: dict[str, str] = field(default_factory=dict)
    #: Results shared between collectors of one gate run (e.g. the Phase 2 evaluations).
    cache: dict[str, Any] = field(default_factory=dict, repr=False)
    _runs: dict[str, list[Conversion]] = field(default_factory=dict, repr=False)

    @property
    def out_dir(self) -> Path:
        """The gate ``--out-dir`` (evidence files are written here)."""
        return self.work_dir.parent

    @property
    def fixtures(self) -> Path:
        return self.repo_root / "fixtures"

    def rel(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.repo_root.resolve()).as_posix()
        except ValueError:
            return path.name

    def signal_expectations(self) -> dict[str, dict[str, Any]]:
        data = json.loads((self.fixtures / "signals" / "expected.json").read_text(encoding="utf-8"))
        files: dict[str, dict[str, Any]] = data["files"]
        return files

    def malformed_expectations(self) -> dict[str, str]:
        path = self.fixtures / "wav-malformed" / "manifest.json"
        expected: dict[str, str] = json.loads(path.read_text(encoding="utf-8"))
        return expected

    def _convert_all(self, run: str, names: list[str], folder: str) -> list[Conversion]:
        out = self.work_dir / "conversions" / run / folder
        results = []
        for name in names:
            wav = self.fixtures / folder / name
            start = time.perf_counter()
            try:
                record: ConversionRecord | None = convert(wav, out, self.cfg, force=True)
                code = None
            except PareError as exc:
                record, code = getattr(exc, "record", None), exc.code
            results.append(Conversion(name, wav, record, code, time.perf_counter() - start))
        return results

    def conversions(self, run: str = "a") -> list[Conversion]:
        """Every declared valid signal fixture, converted once per ``run`` label."""
        if run not in self._runs:
            self._runs[run] = self._convert_all(run, sorted(self.signal_expectations()), "signals")
        return self._runs[run]

    def malformed_conversions(self) -> list[Conversion]:
        key = "malformed"
        if key not in self._runs:
            names = sorted(self.malformed_expectations())
            self._runs[key] = self._convert_all(key, names, "wav-malformed")
        return self._runs[key]


Collector = Callable[[CollectContext], Evidence]
