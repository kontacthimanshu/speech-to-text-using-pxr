"""SC-075: the report contract the gate emits - committed JSON Schema matches the model and the
exit codes distinguish PASS/FAIL/BLOCKED."""

from __future__ import annotations

import json

from pare.cli.main import ExitCode
from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue
from pare.evaluation.report_schema import export_schema

NAME = "report_contract"
SCHEMA = "src/pare/evaluation/schemas/gate-report.schema.json"


def collect(ctx: CollectContext) -> Evidence:
    from importlib import resources

    committed = json.loads(
        resources.files("pare.evaluation")
        .joinpath("schemas/gate-report.schema.json")
        .read_text(encoding="utf-8")
    )
    schema_current = committed == export_schema()
    exit_codes = (int(ExitCode.GATE_FAIL), int(ExitCode.GATE_BLOCKED)) == (10, 11)
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={"report_contract_ok": MetricValue(observed=schema_current and exit_codes)},
        evidence=[SCHEMA],
        details={
            "schema_current": schema_current,
            "exit_codes": {"PASS": 0, "FAIL": 10, "BLOCKED": 11},  # nosec B105
        },
    )
