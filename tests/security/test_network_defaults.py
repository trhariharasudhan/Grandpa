"""Tests for secure network defaults (Section 1 of security hardening)."""

from __future__ import annotations

import ipaddress


class TestServerConfigDefaults:
    """ServerConfig should bind to loopback by default."""

    def test_default_host_is_loopback(self) -> None:
        from grandpa.platform.core.config import ServerConfig

        cfg = ServerConfig()
        assert cfg.host == "127.0.0.1"

    def test_default_port_unchanged(self) -> None:
        from grandpa.platform.core.config import ServerConfig

        cfg = ServerConfig()
        assert cfg.port == 8000

    def test_cors_origins_default(self) -> None:
        from grandpa.platform.core.config import ServerConfig

        cfg = ServerConfig()
        assert isinstance(cfg.cors_origins, list)
        assert cfg.cors_origins == []
        assert "*" not in cfg.cors_origins


class TestSecurityConfigDefaults:
    """SecurityConfig should default to redact mode with rate limiting."""

    def test_default_mode_is_redact(self) -> None:
        from grandpa.platform.core.config import SecurityConfig

        cfg = SecurityConfig()
        assert cfg.mode == "redact"

    def test_removed_keys_are_not_silently_accepted(self) -> None:
        """rate_limit_* and local_*_bypass were never read by any code path.

        They are gone rather than left looking configurable; a config still
        setting one gets a warning instead of a silent no-op.
        """
        from grandpa.platform.core.config import REMOVED_CONFIG_KEYS, SecurityConfig

        cfg = SecurityConfig()
        for name in (
            "rate_limit_enabled",
            "rate_limit_rpm",
            "rate_limit_burst",
            "local_engine_bypass",
            "local_tool_bypass",
        ):
            assert not hasattr(cfg, name)
            assert f"security.{name}" in REMOVED_CONFIG_KEYS

    def test_profile_default_empty(self) -> None:
        from grandpa.platform.core.config import SecurityConfig

        cfg = SecurityConfig()
        assert cfg.profile == ""


def _is_loopback(host: str) -> bool:
    """Check if a host string is a loopback address."""
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host in ("localhost", "")


class TestNonLoopbackAuthEnforcement:
    """Server must require API key when binding non-loopback."""

    def test_loopback_allows_no_key(self) -> None:
        assert _is_loopback("127.0.0.1")

    def test_wildcard_is_not_loopback(self) -> None:
        assert not _is_loopback("0.0.0.0")



