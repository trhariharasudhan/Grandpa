"""Tests for secure network defaults (Section 1 of security hardening)."""

from __future__ import annotations

import ipaddress

import pytest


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

    def test_non_loopback_requires_key(self) -> None:
        starlette = pytest.importorskip("starlette")  # noqa: F841
        from grandpa.platform.server.auth_middleware import check_bind_safety

        try:
            check_bind_safety("0.0.0.0", api_key="")
            assert False, "Should have raised"
        except SystemExit:
            pass

    def test_non_loopback_with_key_ok(self) -> None:
        starlette = pytest.importorskip("starlette")  # noqa: F841
        from grandpa.platform.server.auth_middleware import check_bind_safety

        check_bind_safety("0.0.0.0", api_key="oj_sk_test123")


class TestCORSConfiguration:
    """CORS should use configured origins, not wildcard."""

    def test_create_app_uses_configured_origins(self) -> None:
        pytest.importorskip("fastapi")
        from unittest.mock import MagicMock

        from fastapi.testclient import TestClient

        from grandpa.platform.server.app import create_app

        mock_engine = MagicMock()
        mock_engine.health.return_value = True
        mock_engine.list_models.return_value = ["test-model"]

        app = create_app(
            mock_engine,
            "test-model",
            cors_origins=["http://localhost:3000"],
        )
        client = TestClient(app)

        resp = client.options(
            "/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert (
            resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
        )

        resp2 = client.options(
            "/health",
            headers={
                "Origin": "http://evil.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert resp2.headers.get("access-control-allow-origin") != "http://evil.com"

    def test_default_origins_do_not_enable_browser_clients(self) -> None:
        """The CLI-first server does not enable browser origins by default."""
        pytest.importorskip("fastapi")
        from unittest.mock import MagicMock

        from fastapi.testclient import TestClient

        from grandpa.platform.server.app import create_app

        mock_engine = MagicMock()
        mock_engine.health.return_value = True
        mock_engine.list_models.return_value = ["test-model"]

        app = create_app(mock_engine, "test-model")
        client = TestClient(app)

        resp = client.options(
            "/v1/chat/completions",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert resp.headers.get("access-control-allow-origin") is None
