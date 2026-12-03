"""Grandpa's server is private until the user opens it up on purpose."""

from __future__ import annotations

from grandpa.core.config import REMOVED_CONFIG_KEYS, SecurityConfig, ServerConfig


def test_the_server_listens_only_on_this_pc_with_no_outside_sites() -> None:
    server = ServerConfig()
    assert server.host == "127.0.0.1"
    assert server.port == 8000
    assert server.cors_origins == []


def test_no_security_profile_until_setup_picks_one() -> None:
    assert SecurityConfig().profile == ""


def test_settings_that_never_did_anything_are_gone_and_warned_about() -> None:
    for name in (
        "rate_limit_enabled",
        "rate_limit_rpm",
        "rate_limit_burst",
        "local_engine_bypass",
        "local_tool_bypass",
    ):
        assert not hasattr(SecurityConfig(), name)
        assert f"security.{name}" in REMOVED_CONFIG_KEYS
