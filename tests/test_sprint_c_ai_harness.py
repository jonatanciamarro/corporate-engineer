"""Shift-Left TDD: Sprint C -- rede, sonda LLM do sysinit e reachability CLI (IMP-0120/0121/0123)."""

from __future__ import annotations

import json
import socket
import subprocess
from pathlib import Path

import pytest

from corporate_engineer.models import SysInitProbeStatus
from corporate_engineer.orchestrator.swarm_llm import probe_swarm_llm_readiness
from corporate_engineer.quality.wiring_auditor import RuntimeReachabilityAudit
from corporate_engineer.system_one.repo_extractor import RepoDatasetExtractor

REPO_ROOT = Path(__file__).resolve().parents[1]

# TEST-NET-1 (RFC 5737): guaranteed non-routable, so the RED run fails fast
# with a timeout instead of reaching a real host.
_UNROUTABLE = ("192.0.2.1", 9)


# --- IMP-0120: guarda de rede ------------------------------------------------


def test_external_network_is_blocked_by_default() -> None:
    with pytest.raises(RuntimeError, match="network access blocked"):
        socket.create_connection(_UNROUTABLE, timeout=0.1)


def test_loopback_connections_are_allowed() -> None:
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    client = socket.socket()
    try:
        client.connect(server.getsockname())
    finally:
        client.close()
        server.close()


@pytest.mark.allow_network
def test_allow_network_marker_bypasses_guard() -> None:
    with pytest.raises(OSError):
        socket.create_connection(_UNROUTABLE, timeout=0.1)


# --- IMP-0121: sonda swarm_llm do sysinit -----------------------------------


def test_sysinit_reports_swarm_llm_probe(tmp_path: Path) -> None:
    check = probe_swarm_llm_readiness(tmp_path, environ={})

    assert check.probe_id == "swarm_llm"
    assert check.status == SysInitProbeStatus.PASS
    assert check.evidence["provider"] == "opencode"


def test_sysinit_swarm_llm_warns_on_missing_http_key(tmp_path: Path) -> None:
    check = probe_swarm_llm_readiness(tmp_path, environ={"CORP_SWARM_PROVIDER": "openrouter"})

    assert check.status == SysInitProbeStatus.WARN
    assert check.evidence["key_configured"] is False
    assert "openrouter" in check.detail


# --- IMP-0123: denylist CLI_ONLY ---------------------------------------------


def _cli_only_workspace(root: Path) -> None:
    pkg = root / "src" / "corporate_engineer"
    (pkg / "__init__.py").parent.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "cli_tool.py").write_text("def run() -> int:\n    return 1\n", encoding="utf-8")
    (pkg / "cli").mkdir()
    (pkg / "cli" / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "cli" / "main.py").write_text(
        "from corporate_engineer.cli_tool import run\n", encoding="utf-8"
    )
    hooks = root / ".agents" / "hooks.json"
    hooks.parent.mkdir(parents=True)
    hooks.write_text(json.dumps({}), encoding="utf-8")


def test_cli_only_allowlist_is_explicit_and_still_visible(tmp_path: Path) -> None:
    _cli_only_workspace(tmp_path)

    blocked = RuntimeReachabilityAudit(workspace_root=tmp_path, offline_allowlist=()).run()
    assert blocked.cli_only_modules == ["corporate_engineer.cli_tool"]
    assert blocked.passed is False

    allowed = RuntimeReachabilityAudit(
        workspace_root=tmp_path,
        offline_allowlist=(),
        cli_only_allowlist=("corporate_engineer.cli_tool",),
    ).run()
    # Allowed CLI-only code stays visible: the allowlist silences the gate, not the report.
    assert allowed.cli_only_modules == ["corporate_engineer.cli_tool"]
    assert allowed.passed is True


def test_stale_cli_only_allowlist_entry_fails(tmp_path: Path) -> None:
    _cli_only_workspace(tmp_path)

    report = RuntimeReachabilityAudit(
        workspace_root=tmp_path,
        offline_allowlist=(),
        cli_only_allowlist=("corporate_engineer.ghost_mod",),
    ).run()

    assert "corporate_engineer.ghost_mod" in report.stale_allowlist_modules
    assert report.passed is False
    assert any("ghost_mod" in action for action in report.remediation_actions)


# --- IMP-0122: janela de commits para o holdout v3 ---------------------------


def test_git_log_extraction_forwards_commit_window_and_skips_merges() -> None:
    captured: list[list[str]] = []

    def fake_runner(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        captured.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    extractor = RepoDatasetExtractor(
        workspace_root=REPO_ROOT,
        git_runner=fake_runner,  # type: ignore[arg-type]
    )
    extractor.extract_from_git_history(max_commits=5, since="2026-12-13", skip_merges=True)

    assert captured
    assert "--since=2026-12-13" in captured[0]
    assert "--no-merges" in captured[0]


def test_dataset_cli_exposes_commit_window_flags() -> None:
    import argparse

    from corporate_engineer.cli.commands.system_one import register_dataset_parser

    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")
    register_dataset_parser(subparsers)

    args = parser.parse_args(["dataset", "extract-repo", "--since", "2026-12-13", "--no-merges"])

    assert args.since == "2026-12-13"
    assert args.no_merges is True
