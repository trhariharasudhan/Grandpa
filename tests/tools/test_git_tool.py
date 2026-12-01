"""Tests for the git tools (status, diff, commit, log), run against real git."""

from __future__ import annotations

import subprocess
from contextlib import nullcontext
from unittest.mock import patch

import pytest

from grandpa.actions.tools.git_tool import (
    GitCommitTool,
    GitDiffTool,
    GitLogTool,
    GitStatusTool,
)


def _init_repo(path):
    """Initialize a git repo with an initial commit at *path*."""
    subprocess.run(
        ["git", "init"],
        cwd=str(path),
        capture_output=True,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "test@test.com"],
        cwd=str(path),
        capture_output=True,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=str(path),
        capture_output=True,
        check=True,
    )
    # Create an initial commit so HEAD exists
    readme = path / "README.md"
    readme.write_text("# Test Repo\n")
    subprocess.run(
        ["git", "add", "."],
        cwd=str(path),
        capture_output=True,
        check=True,
    )
    subprocess.run(
        ["git", "commit", "-m", "Initial commit"],
        cwd=str(path),
        capture_output=True,
        check=True,
    )


# ---------------------------------------------------------------------------
# TestGitStatusTool
# ---------------------------------------------------------------------------


class TestGitStatusTool:
    def test_spec(self):
        tool = GitStatusTool()
        assert tool.spec.name == "git_status"
        assert tool.spec.category == "vcs"
        assert "file:read" in tool.spec.required_capabilities

    def test_tool_id(self):
        tool = GitStatusTool()
        assert tool.tool_id == "git_status"


    def test_to_openai_function(self):
        tool = GitStatusTool()
        fn = tool.to_openai_function()
        assert fn["type"] == "function"
        assert fn["function"]["name"] == "git_status"


# ---------------------------------------------------------------------------
# TestGitDiffTool
# ---------------------------------------------------------------------------


class TestGitDiffTool:
    def test_spec(self):
        tool = GitDiffTool()
        assert tool.spec.name == "git_diff"
        assert tool.spec.category == "vcs"
        assert "file:read" in tool.spec.required_capabilities

    def test_tool_id(self):
        tool = GitDiffTool()
        assert tool.tool_id == "git_diff"


# ---------------------------------------------------------------------------
# TestGitCommitTool
# ---------------------------------------------------------------------------


class TestGitCommitTool:
    def test_spec(self):
        tool = GitCommitTool()
        assert tool.spec.name == "git_commit"
        assert tool.spec.category == "vcs"
        assert "file:write" in tool.spec.required_capabilities
        assert tool.spec.requires_confirmation is True

    def test_tool_id(self):
        tool = GitCommitTool()
        assert tool.tool_id == "git_commit"

    def test_no_message(self):
        tool = GitCommitTool()
        result = tool.execute(message="")
        assert result.success is False
        assert "No commit message" in result.content

    def test_no_message_param(self):
        tool = GitCommitTool()
        result = tool.execute()
        assert result.success is False
        assert "No commit message" in result.content

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_commit_staged_files(self, tmp_path):
        _init_repo(tmp_path)
        (tmp_path / "new.txt").write_text("hello")
        subprocess.run(
            ["git", "add", "new.txt"],
            cwd=str(tmp_path),
            capture_output=True,
            check=True,
        )
        tool = GitCommitTool()
        result = tool.execute(
            message="Add new file",
            repo_path=str(tmp_path),
        )
        assert result.success is True
        assert result.metadata["returncode"] == 0

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_stage_and_commit(self, tmp_path):
        _init_repo(tmp_path)
        (tmp_path / "a.txt").write_text("aaa")
        (tmp_path / "b.txt").write_text("bbb")
        tool = GitCommitTool()
        result = tool.execute(
            message="Add a and b",
            repo_path=str(tmp_path),
            files="a.txt,b.txt",
        )
        assert result.success is True
        # Verify both files were committed
        log_output = subprocess.run(
            ["git", "log", "--oneline", "-1"],
            cwd=str(tmp_path),
            capture_output=True,
            text=True,
        )
        assert "Add a and b" in log_output.stdout

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_stage_all_files(self, tmp_path):
        _init_repo(tmp_path)
        (tmp_path / "x.txt").write_text("xxx")
        tool = GitCommitTool()
        result = tool.execute(
            message="Stage all",
            repo_path=str(tmp_path),
            files=".",
        )
        assert result.success is True

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_commit_nothing_staged(self, tmp_path):
        _init_repo(tmp_path)
        tool = GitCommitTool()
        result = tool.execute(
            message="Empty commit attempt",
            repo_path=str(tmp_path),
        )
        # git commit with nothing staged fails
        assert result.success is False

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_stage_nonexistent_file(self, tmp_path):
        _init_repo(tmp_path)
        tool = GitCommitTool()
        result = tool.execute(
            message="Bad stage",
            repo_path=str(tmp_path),
            files="does_not_exist.txt",
        )
        assert result.success is False
        assert "git add failed" in result.content

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_empty_files_string(self, tmp_path):
        _init_repo(tmp_path)
        tool = GitCommitTool()
        result = tool.execute(
            message="Empty files",
            repo_path=str(tmp_path),
            files="  ,  ,  ",
        )
        assert result.success is False
        assert "Empty files list" in result.content

    def test_git_not_found(self):
        tool = GitCommitTool()
        with patch("grandpa.actions.tools.git_tool.shutil.which", return_value=None):
            result = tool.execute(message="test")
        assert result.success is False
        assert "not found" in result.content

    def test_message_required_in_spec(self):
        tool = GitCommitTool()
        assert "message" in tool.spec.parameters["required"]


# ---------------------------------------------------------------------------
# TestGitLogTool
# ---------------------------------------------------------------------------


class TestGitLogTool:
    def test_spec(self):
        tool = GitLogTool()
        assert tool.spec.name == "git_log"
        assert tool.spec.category == "vcs"
        assert "file:read" in tool.spec.required_capabilities

    def test_tool_id(self):
        tool = GitLogTool()
        assert tool.tool_id == "git_log"


    def test_default_count_is_10(self):
        tool = GitLogTool()
        # Verify via spec that default is documented
        desc = tool.spec.parameters["properties"]["count"]["description"]
        assert "10" in desc


    def test_to_openai_function(self):
        tool = GitLogTool()
        fn = tool.to_openai_function()
        assert fn["type"] == "function"
        assert fn["function"]["name"] == "git_log"


# ---------------------------------------------------------------------------
# Real git, end to end
# ---------------------------------------------------------------------------


class TestGitToolsEndToEnd:
    """The git tools run git and report what it said."""

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_status_works(self, tmp_path):
        _init_repo(tmp_path)
        (tmp_path / "new_file.txt").write_text("hello")
        with nullcontext():
            result = GitStatusTool().execute(repo_path=str(tmp_path))
        assert result.success is True
        assert "new_file.txt" in result.content
        assert result.metadata["returncode"] == 0

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_diff_works(self, tmp_path):
        _init_repo(tmp_path)
        (tmp_path / "README.md").write_text("# Changed\n")
        with nullcontext():
            result = GitDiffTool().execute(repo_path=str(tmp_path))
        assert result.success is True
        assert "Changed" in result.content

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_diff_staged_works(self, tmp_path):
        """Staged changes are shown."""
        _init_repo(tmp_path)
        (tmp_path / "README.md").write_text("# Staged\n")
        subprocess.run(
            ["git", "add", "README.md"],
            cwd=str(tmp_path),
            capture_output=True,
            check=True,
        )
        with nullcontext():
            result = GitDiffTool().execute(repo_path=str(tmp_path), staged=True)
        assert result.success is True
        assert "Staged" in result.content

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_log_works(self, tmp_path):
        _init_repo(tmp_path)
        with nullcontext():
            result = GitLogTool().execute(repo_path=str(tmp_path))
        assert result.success is True
        assert "Initial commit" in result.content

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_commit_adds_a_file(self, tmp_path):
        _init_repo(tmp_path)
        (tmp_path / "new.txt").write_text("hello")
        with nullcontext():
            result = GitCommitTool().execute(
                message="Add new file",
                repo_path=str(tmp_path),
                files="new.txt",
            )
        assert result.success is True

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_log_count_is_honoured(self, tmp_path):
        """``count`` limits the number of log lines."""
        _init_repo(tmp_path)
        for i in range(4):
            (tmp_path / f"f{i}.txt").write_text(str(i))
            subprocess.run(
                ["git", "add", "."], cwd=str(tmp_path), capture_output=True, check=True
            )
            subprocess.run(
                ["git", "commit", "-m", f"Commit {i}"],
                cwd=str(tmp_path),
                capture_output=True,
                check=True,
            )
        with nullcontext():
            result = GitLogTool().execute(repo_path=str(tmp_path), count=2)
        assert result.success is True
        lines = [ln for ln in result.content.strip().splitlines() if ln.strip()]
        assert len(lines) == 2

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_log_oneline_false_is_honoured(self, tmp_path):
        """``oneline=False`` gives the full log format."""
        _init_repo(tmp_path)
        with nullcontext():
            result = GitLogTool().execute(repo_path=str(tmp_path), oneline=False)
        assert result.success is True
        assert "Author:" in result.content

    @pytest.mark.real_actions(reason="reaches the real subprocess.Popen")
    def test_no_tool_raises(self, tmp_path):
        """None of the git tools may raise; they return a ToolResult."""
        _init_repo(tmp_path)
        calls = [
            (GitStatusTool(), {}),
            (GitDiffTool(), {}),
            (GitDiffTool(), {"staged": True}),
            (GitLogTool(), {}),
        ]
        with nullcontext():
            for tool, kwargs in calls:
                result = tool.execute(repo_path=str(tmp_path), **kwargs)
                assert isinstance(result.content, str)
