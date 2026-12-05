"""GOV-001: the owner's decision record for increment scope and the Principle I codec choice.

Only the owner may set ``status: ACCEPTED`` with ``decided_by`` and ``date`` (FR-060). Until then
the criterion is BLOCKED - a missing prerequisite - never PENDING_OWNER and never PASS."""

from __future__ import annotations

import re
from pathlib import Path

from pare.evaluation.collectors.base import CollectContext, Evidence, MetricValue, blocked

NAME = "governance"
RECORD = Path("docs") / "decisions" / "0001-increment-001-scope.md"
_FIELD = re.compile(r'^(\w+):\s*"?(.*?)"?\s*$')


def front_matter(path: Path) -> dict[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    fields: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        match = _FIELD.match(line.strip())
        if match:
            fields[match.group(1)] = match.group(2)
    return fields


def collect_governance(path: Path) -> Evidence:
    if not path.is_file():
        return blocked(NAME, f"decision record {path.name} is missing")
    fields = front_matter(path)
    missing = [k for k in ("decided_by", "date") if not fields.get(k)]
    if fields.get("status") != "ACCEPTED" or missing:
        return blocked(
            NAME,
            f"owner decision not recorded: status={fields.get('status') or 'none'} "
            f"(needs ACCEPTED with decided_by and date; only the owner fills these)",
            status=fields.get("status"),
        )
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={"owner_decision_accepted": MetricValue(observed=True)},
        evidence=[RECORD.as_posix()],
        details={
            "codec_backend_option": fields.get("decision", ""),
            "decided_by": fields["decided_by"],
            "date": fields["date"],
        },
    )


def collect(ctx: CollectContext) -> Evidence:
    return collect_governance(ctx.repo_root / RECORD)
