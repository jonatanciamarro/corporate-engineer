"""Shift-Left TDD: autenticacao GitHub e criacao automatica de PR no DELIVER.

Cobre o preflight de sessao (`gh auth status`, sem ler cookies de navegador) e a
criacao idempotente do Pull Request via `gh`, com guardas de branch/dry-run.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from corporate_engineer import git_utils


def _completed(
    returncode: int = 0, stdout: str = "", stderr: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


def test_check_github_auth_uses_gh_status(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        return _completed(0)

    monkeypatch.setattr(git_utils.subprocess, "run", fake_run)
    assert git_utils.check_github_auth(Path(".")) is True
    assert calls[0][:3] == ["gh", "auth", "status"]


def test_check_github_auth_false_on_nonzero_exit(monkeypatch) -> None:
    monkeypatch.setattr(
        git_utils.subprocess, "run", lambda cmd, **kwargs: _completed(1, stderr="not logged in")
    )
    assert git_utils.check_github_auth(Path(".")) is False


def test_check_github_auth_false_when_gh_missing(monkeypatch) -> None:
    def fake_run(cmd, **kwargs):
        raise FileNotFoundError("gh")

    monkeypatch.setattr(git_utils.subprocess, "run", fake_run)
    assert git_utils.check_github_auth(Path(".")) is False


def test_ensure_github_auth_reuses_existing_session(monkeypatch) -> None:
    monkeypatch.setattr(git_utils, "check_github_auth", lambda *a, **k: True)
    assert git_utils.ensure_github_auth(Path(".")) == "keyring"


def test_ensure_github_auth_never_opens_browser_without_consent(monkeypatch) -> None:
    monkeypatch.setattr(git_utils, "check_github_auth", lambda *a, **k: False)

    def fake_run(cmd, **kwargs):
        raise AssertionError(f"unexpected command: {cmd}")

    monkeypatch.setattr(git_utils.subprocess, "run", fake_run)
    assert git_utils.ensure_github_auth(Path("."), allow_web_login=False) == "none"


def test_ensure_github_auth_runs_browser_login_when_allowed(monkeypatch) -> None:
    state = {"authenticated": False}
    monkeypatch.setattr(git_utils, "check_github_auth", lambda *a, **k: state["authenticated"])
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        state["authenticated"] = True
        return _completed(0)

    monkeypatch.setattr(git_utils.subprocess, "run", fake_run)
    assert git_utils.ensure_github_auth(Path("."), allow_web_login=True) == "web-login"
    assert calls[0][:5] == ["gh", "auth", "login", "--hostname", "github.com"]
    assert "--web" in calls[0]


def test_create_pull_request_returns_existing_pr(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        return _completed(0, stdout="https://github.com/o/r/pull/9\n")

    monkeypatch.setattr(git_utils.subprocess, "run", fake_run)
    monkeypatch.setattr(git_utils, "get_current_branch", lambda *a, **k: "feat/x")

    result = git_utils.create_pull_request(repo_path=Path("."), base="main")
    assert result["created"] is False
    assert result["url"] == "https://github.com/o/r/pull/9"
    assert calls[0][:4] == ["gh", "pr", "list", "--head"]


def test_create_pull_request_creates_when_absent(monkeypatch) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        if cmd[:3] == ["gh", "pr", "list"]:
            return _completed(0, stdout="")
        if cmd[:3] == ["gh", "pr", "create"]:
            return _completed(0, stdout="https://github.com/o/r/pull/10\n")
        return _completed(0)

    monkeypatch.setattr(git_utils.subprocess, "run", fake_run)
    monkeypatch.setattr(git_utils, "get_current_branch", lambda *a, **k: "feat/x")

    result = git_utils.create_pull_request(repo_path=Path("."), base="main", title="t", body="b")
    assert result["created"] is True
    assert result["url"] == "https://github.com/o/r/pull/10"
    create_cmd = next(cmd for cmd in calls if cmd[:3] == ["gh", "pr", "create"])
    assert "--base" in create_cmd and "--head" in create_cmd


def test_create_pull_request_refuses_base_branch(monkeypatch) -> None:
    def fake_run(cmd, **kwargs):
        raise AssertionError(f"unexpected command: {cmd}")

    monkeypatch.setattr(git_utils.subprocess, "run", fake_run)
    monkeypatch.setattr(git_utils, "get_current_branch", lambda *a, **k: "main")

    result = git_utils.create_pull_request(repo_path=Path("."), base="main")
    assert result["created"] is False
    assert "cannot target" in result["reason"]


def test_run_parser_exposes_delivery_flags() -> None:
    from corporate_engineer.cli.parser import build_parser

    args = build_parser().parse_args(
        ["run", "--ticket", "T-1", "--task", "x", "--create-pr", "--allow-web-auth"]
    )
    assert args.create_pr is True
    assert args.allow_web_auth is True
