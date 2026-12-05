"""SC-071: decoded PXR is the only input of reconstruction, no forbidden ASR module is loaded or
installed, and network access is refused by default."""

from __future__ import annotations

from importlib import metadata
from pathlib import Path

from pare.config.loader import config_from_dict
from pare.errors import NetworkDisabledError
from pare.evaluation.collectors.base import (
    CollectContext,
    Evidence,
    blocked,
    data_files_opened,
    rate,
)
from pare.guards.file_audit import record_opens
from pare.guards.forbidden import FORBIDDEN_MODULES, loaded_forbidden_modules
from pare.guards.network import require_network
from pare.pipeline import reconstruct

NAME = "offline_guard"


def collect(ctx: CollectContext) -> Evidence:
    done = [c for c in ctx.conversions("a") if c.record is not None and c.record.pxr_path]
    if not done:
        return blocked(NAME, "no converted fixture to decode")
    record = done[0].record
    if record is None or not record.pxr_path or not record.sidecar_path:
        return blocked(NAME, "converted fixture has no PXR/sidecar")
    with record_opens() as opened:
        reconstruct(record.pxr_path, record.sidecar_path)
    files = data_files_opened(opened)
    only_pxr = set(files) == {Path(record.pxr_path).name, Path(record.sidecar_path).name}
    forbidden_loaded = loaded_forbidden_modules()
    installed = sorted(
        d.metadata["Name"]
        for d in metadata.distributions()
        if (d.metadata["Name"] or "").lower() in FORBIDDEN_MODULES
    )
    try:
        require_network(config_from_dict({}, ctx.repo_root), allow_network=True, purpose="probe")
        network_refused = False
    except NetworkDisabledError:
        network_refused = True
    checks = {
        "reconstruction_reads_only_pxr_and_sidecar": only_pxr,
        "no_forbidden_modules_loaded": not forbidden_loaded,
        "no_forbidden_distributions_installed": not installed,
        "network_disabled_by_default": network_refused,
    }
    return Evidence(
        collector=NAME,
        status="ok",
        metrics={"offline_checks_rate": rate(sum(checks.values()), len(checks))},
        evidence=["src/pare/guards"],
        details={
            "checks": checks,
            "files_opened": files,
            "forbidden_modules_loaded": forbidden_loaded,
            "forbidden_distributions_installed": installed,
        },
    )
