"""Tests for ``Grandpa doctor`` CLI command."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from grandpa.frontend.cli import cli, doctor_cmd
from grandpa.frontend.cli.doctor_cmd import (
    CheckResult,
    DoctorSection,
    _check_background_scheduler_ready,
    _check_config_exists,
    _check_default_model,
    _check_python_version,
    _check_runtime_environment,
)


def _one_section(*checks: CheckResult) -> list[DoctorSection]:
    return [DoctorSection("Core Runtime", list(checks))]


@pytest.fixture
def dashboard():
    """Doctor with a fixed dashboard, so the test does not depend on the PC."""
    with patch(
        "grandpa.frontend.cli.doctor_cmd._build_doctor_dashboard",
        return_value=_one_section(
            CheckResult("Ollama", "ok", "Ready"),
            CheckResult("Default model", "warn", "odin-x is not on any running engine"),
        ),
    ):
        yield


def test_doctor_explains_itself() -> None:
    result = CliRunner().invoke(cli, ["doctor", "--help"])
    assert result.exit_code == 0 and "doctor" in result.output.lower()


def test_the_dashboard_summary_and_fixes(dashboard) -> None:
    result = CliRunner().invoke(cli, ["doctor"])
    assert result.exit_code == 0
    for part in (
        "Doctor Dashboard",
        "Core Runtime",
        "1 passed",
        "1 warnings",
        "How to fix",
    ):
        assert part in result.output


def test_json_gives_every_check_with_its_fields(dashboard) -> None:
    rows = json.loads(CliRunner().invoke(cli, ["doctor", "--json"]).output)
    assert [row["name"] for row in rows] == ["Ollama", "Default model"]
    assert all({"name", "status", "message"} <= set(row) for row in rows)


def test_python_version_passes_here() -> None:
    assert _check_python_version() == CheckResult(
        "Python version", "ok", ".".join(map(str, sys.version_info[:3]))
    )


class TestRuntimeEnvironmentChecks:
    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_runtime_checks_report_python_and_grandpa_environment(self) -> None:
        results = _check_runtime_environment()
        names = {result.name for result in results}

        assert "Python executable" in names
        assert "Grandpa executable" in names
        assert "Grandpa executables on PATH" in names
        assert "Active virtual environment" in names
        assert "Project root" in names

    def test_runtime_checks_warn_when_duplicate_executables_exist(
        self, tmp_path: Path
    ) -> None:
        # Build a real two-install layout on disk rather than naming absolute
        # paths. _duplicate_launcher_guidance only emits the pip remediation
        # when `scripts_dir.parent / "python.exe"` exists on the filesystem
        # (doctor_cmd.py:139), so the previous hardcoded
        # C:\Users\ASUS\...\Python311\ made the assertion pass only on a machine
        # where that interpreter happened to be installed. It failed on CI for
        # that reason alone, having never exercised the branch anywhere else.
        project_root = tmp_path / "project"
        preferred_dir = project_root / ".venv" / "Scripts"
        preferred_dir.mkdir(parents=True)
        preferred = preferred_dir / "grandpa.exe"
        preferred.write_text("", encoding="utf-8")

        other_root = tmp_path / "other-python"
        other_scripts = other_root / "Scripts"
        other_scripts.mkdir(parents=True)
        other = other_scripts / "grandpa.exe"
        other.write_text("", encoding="utf-8")
        # The interpreter beside the duplicate is what unlocks the pip guidance.
        (other_root / "python.exe").write_text("", encoding="utf-8")

        candidates = [str(preferred), str(other)]
        with (
            patch(
                "grandpa.frontend.cli.doctor_cmd._grandpa_executable_candidates",
                return_value=candidates,
            ),
            patch(
                "grandpa.frontend.cli.doctor_cmd._project_root",
                return_value=project_root,
            ),
            patch(
                "grandpa.frontend.cli.doctor_cmd._probe_executable",
                return_value=("works", "Grandpa 1.0"),
            ),
        ):
            results = _check_runtime_environment()

        duplicate = next(
            result
            for result in results
            if result.name == "Grandpa executable duplicates"
        )
        details = str(duplicate.details)
        assert duplicate.status == "warn"
        assert "2 executables" in duplicate.message
        assert doctor_cmd._safe_launcher() in details
        assert "pip uninstall grandpa" in details
        # The remediation must name the duplicate's interpreter, not the
        # preferred one -- that is the whole point of the guidance.
        assert str(other_root / "python.exe") in details
        assert str(other) in details


def test_a_missing_config_is_a_warning() -> None:
    with patch(
        "grandpa.frontend.cli.doctor_cmd.DEFAULT_CONFIG_PATH",
        Path("/tmp/nonexistent/config.toml"),
    ):
        result = _check_config_exists()
    assert result.status == "warn" and "Not found" in result.message


@pytest.fixture
def engines(monkeypatch):
    """Two engines in use: 'ollama' answers with models, 'spare' does not."""
    from grandpa.ai.engine import finder
    from grandpa.core.registry import EngineRegistry

    for name in ("ollama", "spare", "unused"):
        EngineRegistry.register_or_replace(name, object)
    up = MagicMock(
        health=lambda: True, list_models=lambda: [f"odin-{i}" for i in range(7)]
    )
    down = MagicMock(health=lambda: False)
    monkeypatch.setattr(
        finder, "build_engine", lambda name, config: up if name == "ollama" else down
    )
    monkeypatch.setattr(
        doctor_cmd, "_active_engine_keys", lambda config=None: {"ollama", "spare"}
    )
    monkeypatch.setattr(doctor_cmd, "_ensure_engines_imported", lambda: None)


def test_engines_in_use_are_probed_and_others_are_optional(engines) -> None:
    found = {c.name: (c.status, c.message) for c in doctor_cmd._check_engines()}
    assert found["Engine: ollama"] == ("ok", "Reachable")
    assert found["Engine: spare"][0] == "warn"
    assert found["Engine: unused"] == ("info", "Not in use")


def test_models_are_listed_five_then_a_count(engines) -> None:
    (models,) = doctor_cmd._check_models()
    assert models.name == "Models: ollama"
    assert models.message.endswith("and 2 more")


def test_no_default_model_means_grandpa_picks() -> None:
    config = MagicMock()
    config.intelligence.default_model = ""
    with patch("grandpa.frontend.cli.doctor_cmd.load_config", return_value=config):
        result = _check_default_model()
    assert result.status == "ok" and "auto" in result.message.lower()


class TestBackgroundSchedulerReadiness:
    def test_fastapi_absence_is_optional_warning(self) -> None:
        missing = ModuleNotFoundError("No module named 'fastapi'")
        missing.name = "fastapi"

        with (
            patch(
                "builtins.__import__",
                side_effect=missing,
            ),
        ):
            result = _check_background_scheduler_ready()

        assert result.status == "warn"
        assert result.message == "Missing/optional"
        assert result.details is not None
        assert "server extra" in result.details


def test_fixes_use_the_windows_launcher_with_its_backslash(monkeypatch) -> None:
    """``.\\grandpa.cmd`` broke the regex replacement and crashed doctor."""
    monkeypatch.setenv("GRANDPA_LAUNCHER", "grandpa.cmd")
    check = CheckResult("Thing", "warn", "Off", details="Run `grandpa setup` to fix it")
    assert ".\\grandpa.cmd setup" in doctor_cmd.fix_for(check)
