from __future__ import annotations

import pytest

from grandpa.core.services import service_diagnostics, service_names


@pytest.mark.real_actions(
    reason="reaches the real grandpa.backend.browser_control.execute_browser_action"
)
def test_service_registry_reports_expected_facades():
    data = service_diagnostics()

    assert data["service_count"] >= 8
    assert "skills" in service_names()
    assert "planner" in service_names()
    assert "release_gate" in service_names()
    assert all("health" in service for service in data["services"])
    assert all("readiness" in service for service in data["services"])








