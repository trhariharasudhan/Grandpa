"""Wire the existing HeuristicRouter into the RouterPolicyRegistry."""

from __future__ import annotations

from grandpa.brain.learning.routing.router import HeuristicRouter
from grandpa.platform.core.registry import RouterPolicyRegistry


def ensure_registered() -> None:
    """Register HeuristicRouter if not already present."""
    if not RouterPolicyRegistry.contains("heuristic"):
        RouterPolicyRegistry.register_value("heuristic", HeuristicRouter)


ensure_registered()
