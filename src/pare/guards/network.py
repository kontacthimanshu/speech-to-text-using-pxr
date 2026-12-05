"""Offline-by-default network guard (research R-016, NFR-001)."""

from __future__ import annotations

from pare.config.schemas import ProjectConfig
from pare.errors import NetworkDisabledError


def require_network(cfg: ProjectConfig, *, allow_network: bool, purpose: str) -> None:
    """Refuse unless the config enables the network AND the caller passed --allow-network."""
    if cfg.network.enabled and allow_network:
        return
    raise NetworkDisabledError(
        "E-NETWORK-DISABLED",
        f"{purpose} needs network access, which is disabled",
        field="network.enabled / --allow-network",
        found=f"enabled={cfg.network.enabled}, allow_network={allow_network}",
        required="network.enabled = true and --allow-network",
    )
