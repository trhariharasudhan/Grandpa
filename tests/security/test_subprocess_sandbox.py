"""Tests for subprocess sandbox — secure process execution."""

from __future__ import annotations

import os
import sys
import tempfile

import pytest

from grandpa.platform.security.subprocess_sandbox import (
    build_safe_env,
    kill_process_tree,
    run_sandboxed,
)

# ---------------------------------------------------------------------------
# build_safe_env tests
# ---------------------------------------------------------------------------


class TestBuildSafeEnv:
    def test_only_safe_vars_included(self) -> None:
        env = build_safe_env()
        # All keys should be from the safe set
        safe_keys = {
            "PATH",
            "HOME",
            "USER",
            "LANG",
            "TERM",
            "SHELL",
            "LC_ALL",
            "LC_CTYPE",
            "TMPDIR",
            "TZ",
        }
        for key in env:
            assert key in safe_keys

    def test_passthrough_works(self) -> None:
        os.environ["MY_CUSTOM_VAR_FOR_TEST"] = "hello"
        try:
            env = build_safe_env(passthrough=["MY_CUSTOM_VAR_FOR_TEST"])
            assert env.get("MY_CUSTOM_VAR_FOR_TEST") == "hello"
        finally:
            del os.environ["MY_CUSTOM_VAR_FOR_TEST"]

    def test_extra_vars_added(self) -> None:
        env = build_safe_env(extra={"FOO": "bar", "BAZ": "qux"})
        assert env["FOO"] == "bar"
        assert env["BAZ"] == "qux"

    def test_unknown_env_var_excluded(self) -> None:
        os.environ["SUPER_SECRET_KEY_XYZ"] = "secret"
        try:
            env = build_safe_env()
            assert "SUPER_SECRET_KEY_XYZ" not in env
        finally:
            del os.environ["SUPER_SECRET_KEY_XYZ"]


# ---------------------------------------------------------------------------
# run_sandboxed tests
# ---------------------------------------------------------------------------


class TestRunSandboxed:
    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_simple_echo(self) -> None:
        result = run_sandboxed("echo hello", timeout=10.0)
        assert result.returncode == 0
        assert "hello" in result.stdout
        assert not result.timed_out
        assert not result.killed

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_timeout_kills_process(self) -> None:
        command = (
            f'"{sys.executable}" -c "import time; time.sleep(60)"'
            if sys.platform == "win32"
            else "sleep 60"
        )
        result = run_sandboxed(command, timeout=1.0)
        assert result.timed_out
        assert result.killed
        assert result.returncode == -1

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_working_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            command = "cd" if sys.platform == "win32" else "pwd"
            result = run_sandboxed(command, working_dir=tmpdir, timeout=10.0)
            assert result.returncode == 0
            assert tmpdir in result.stdout.strip()

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_env_isolation(self) -> None:
        os.environ["TEST_SECRET"] = "super_secret_value"
        try:
            command = (
                "echo val=%TEST_SECRET%"
                if sys.platform == "win32"
                else 'echo "val=$TEST_SECRET"'
            )
            result = run_sandboxed(
                command,
                timeout=10.0,
            )
            assert result.returncode == 0
            assert "super_secret_value" not in result.stdout
        finally:
            del os.environ["TEST_SECRET"]

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_output_truncation(self) -> None:
        # Generate output larger than max_output_bytes
        python_cmd = f'"{sys.executable}" -c "print(\'A\' * 200)"'
        result = run_sandboxed(
            python_cmd,
            timeout=10.0,
            max_output_bytes=50,
        )
        assert result.returncode == 0
        assert len(result.stdout) <= 50

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_non_zero_exit_code(self) -> None:
        command = (
            f'"{sys.executable}" -c "import sys; sys.exit(42)"'
            if sys.platform == "win32"
            else "exit 42"
        )
        result = run_sandboxed(command, timeout=10.0)
        assert result.returncode == 42
        assert not result.timed_out


# ---------------------------------------------------------------------------
# kill_process_tree tests
# ---------------------------------------------------------------------------


class TestKillProcessTree:
    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_no_crash_on_nonexistent_pid(self) -> None:
        # Should not raise on a PID that doesn't exist
        kill_process_tree(999999999)
