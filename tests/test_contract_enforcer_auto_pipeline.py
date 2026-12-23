"""Shift-Left TDD: contratos executaveis do Corp-Pipeline (IMP-0065 / ADR-058)."""

from __future__ import annotations

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from corporate_engineer.models import ContractAuditReport, ContractSeverity, ContractViolation
from corporate_engineer.quality.contract_enforcer import ContractEnforcer


def _run(args: list[str], cwd: Path) -> None:
    subprocess.run(args, cwd=str(cwd), check=True, capture_output=True, text=True)


def _git_repo(tmp_path: Path) -> Path:
    _run(["git", "init", "-q", "-b", "main"], tmp_path)
    _run(["git", "config", "user.email", "test@corp.local"], tmp_path)
    _run(["git", "config", "user.name", "Contract Test"], tmp_path)
    (tmp_path / "README.md").write_text("init\n", encoding="utf-8")
    _run(["git", "add", "-A"], tmp_path)
    _run(["git", "commit", "-qm", "chore: init"], tmp_path)
    _run(["git", "checkout", "-qb", "feat/IMP-0065-contracts"], tmp_path)
    return tmp_path


def _record_state(repo: Path, branch: str) -> None:
    (repo / "state.md").write_text(f"| **Branch Ativa** | `{branch}` | nota |\n", encoding="utf-8")


def _ids(report: ContractAuditReport) -> set[str]:
    return {violation.contract_id for violation in report.violations}


# --- branch / commit --------------------------------------------------------


def test_branch_discipline_blocks_main(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    _run(["git", "checkout", "-q", "main"], repo)

    report = ContractEnforcer(repo).audit(scope="commit")

    assert report.passed is False
    assert "branch-discipline" in _ids(report)


def test_branch_discipline_accepts_feature_branch(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)

    report = ContractEnforcer(repo).audit(scope="commit")

    assert not any(
        v.contract_id == "branch-discipline" and v.severity == ContractSeverity.BLOCK
        for v in report.violations
    )


def test_conventional_commit_contract(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)

    bad = ContractEnforcer(repo).audit(scope="message", commit_message="update stuff")
    assert any(
        v.contract_id == "conventional-commit" and v.severity == ContractSeverity.BLOCK
        for v in bad.violations
    )

    good = ContractEnforcer(repo).audit(
        scope="message", commit_message="feat(orchestrator): add contract"
    )
    assert "conventional-commit" not in _ids(good)


# --- PR document ------------------------------------------------------------


def test_pr_document_required_before_push(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    _record_state(repo, "feat/IMP-0065-contracts")
    (repo / "src").mkdir()
    (repo / "src" / "x.py").write_text("x = 1\n", encoding="utf-8")
    _run(["git", "add", "-A"], repo)
    _run(["git", "commit", "-qm", "feat: x"], repo)

    blocked = ContractEnforcer(repo, base_branch="main").audit(scope="push")
    assert "pr-document" in _ids(blocked)

    pr_dir = repo / "docs" / "pull_requests"
    pr_dir.mkdir(parents=True)
    (pr_dir / "PR-CORP-063.md").write_text("# PR\n", encoding="utf-8")
    _run(["git", "add", "-A"], repo)
    _run(["git", "commit", "-qm", "docs(pr): add"], repo)

    clean = ContractEnforcer(repo, base_branch="main").audit(scope="push")
    assert "pr-document" not in _ids(clean)


# --- state.md ---------------------------------------------------------------


def test_state_sync_blocks_branch_mismatch(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    _record_state(repo, "feat/other-branch")

    blocked = ContractEnforcer(repo).audit(scope="stop")
    assert any(
        v.contract_id == "state-branch" and v.severity == ContractSeverity.BLOCK
        for v in blocked.violations
    )

    _record_state(repo, "feat/IMP-0065-contracts")
    clean = ContractEnforcer(repo).audit(scope="stop")
    assert not any(
        v.contract_id == "state-branch" and v.severity == ContractSeverity.BLOCK
        for v in clean.violations
    )


def test_state_sync_accepts_merged_branch_drift(tmp_path: Path) -> None:
    """Post-merge drift is expected: a merged recorded branch must not block."""
    repo = _git_repo(tmp_path)
    _run(["git", "checkout", "-qb", "docs/turnover"], repo)
    _record_state(repo, "feat/IMP-0065-contracts")

    report = ContractEnforcer(repo).audit(scope="stop")

    assert not any(
        v.contract_id == "state-branch" and v.severity == ContractSeverity.BLOCK
        for v in report.violations
    )


def test_state_sync_still_blocks_unmerged_branch_mismatch(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    _run(["git", "checkout", "-qb", "docs/turnover"], repo)
    _record_state(repo, "feat/never-merged-branch")

    report = ContractEnforcer(repo).audit(scope="stop")

    assert any(
        v.contract_id == "state-branch" and v.severity == ContractSeverity.BLOCK
        for v in report.violations
    )


def test_state_sync_warns_on_dirty_tree(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    _record_state(repo, "feat/IMP-0065-contracts")
    (repo / "dirty.txt").write_text("dirty\n", encoding="utf-8")

    report = ContractEnforcer(repo).audit(scope="stop")

    assert any(
        v.contract_id == "state-dirty" and v.severity == ContractSeverity.WARN
        for v in report.violations
    )


def test_state_size_blocks_above_ceiling(tmp_path: Path) -> None:
    """IMP-0114: o state.md nao pode crescer sem turnover para o arquivo historico."""
    repo = _git_repo(tmp_path)
    _record_state(repo, "feat/IMP-0065-contracts")
    (repo / "state.md").write_text("x" * 60_000, encoding="utf-8")

    report = ContractEnforcer(repo).audit(scope="stop")

    assert any(
        v.contract_id == "state-size" and v.severity == ContractSeverity.BLOCK
        for v in report.violations
    )


def test_state_size_accepts_small_state(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    _record_state(repo, "feat/IMP-0065-contracts")

    report = ContractEnforcer(repo).audit(scope="stop")

    assert not any(v.contract_id == "state-size" for v in report.violations)


# --- ADR / registros --------------------------------------------------------


def test_adr_integrity_detects_duplicate_numbers(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    adr_dir = repo / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    body = "# ADR-001: X\n\n- **Status**: Aceito\n\n## Decisão\nA\n\n## Consequências\nB\n"
    (adr_dir / "ADR-001-a.md").write_text(body, encoding="utf-8")
    (adr_dir / "ADR-001-b.md").write_text(body, encoding="utf-8")

    report = ContractEnforcer(repo).audit(scope="docs")

    assert any(
        v.contract_id == "adr-duplicate" and v.severity == ContractSeverity.BLOCK
        for v in report.violations
    )


def test_adr_proposed_with_implemented_ticket_blocks(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    adr_dir = repo / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    (adr_dir / "ADR-900-demo.md").write_text(
        "# ADR-900: Demo (IMP-9999)\n\n- **Status**: Proposto\n\n## Decisão\nA\n\n## Consequências\nB\n",
        encoding="utf-8",
    )
    registry = repo / ".agents" / "orchestration"
    registry.mkdir(parents=True)
    (registry / "improvement-backlog.md").write_text(
        "### IMP-9999: Demo\n- **Status**: `IMPLEMENTED` (ref)\n", encoding="utf-8"
    )

    report = ContractEnforcer(repo).audit(scope="docs")
    assert any(
        v.contract_id == "adr-status" and v.severity == ContractSeverity.BLOCK
        for v in report.violations
    )


def test_registry_truth_detects_missing_class(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    client = repo / "src" / "corporate_engineer" / "mcp" / "client.py"
    client.parent.mkdir(parents=True)
    client.write_text("class RealClient:\n    pass\n", encoding="utf-8")
    registry = repo / ".agents" / "orchestration"
    registry.mkdir(parents=True)
    registry_file = registry / "integration-registry.md"
    registry_file.write_text(
        "| **MCP** | `GhostClient` (`mcp/client.py`) | x | AVAILABLE |\n", encoding="utf-8"
    )

    blocked = ContractEnforcer(repo).audit(scope="docs")
    assert any(
        v.contract_id == "registry-truth" and v.severity == ContractSeverity.BLOCK
        for v in blocked.violations
    )

    registry_file.write_text(
        "| **MCP** | `RealClient` (`mcp/client.py`) | x | AVAILABLE |\n", encoding="utf-8"
    )
    clean = ContractEnforcer(repo).audit(scope="docs")
    assert "registry-truth" not in _ids(clean)


# --- reachability de .agents ------------------------------------------------


def _orphan_skill(repo: Path) -> None:
    skill = repo / ".agents" / "skills" / "orphan-skill"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: orphan-skill\n---\n", encoding="utf-8")


def test_agents_reachability_blocks_new_orphan(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    _orphan_skill(repo)

    report = ContractEnforcer(repo).audit(scope="docs")
    assert any(
        v.contract_id == "agents-reachability" and v.severity == ContractSeverity.BLOCK
        for v in report.violations
    )


def test_agents_reachability_allowlist_requires_reason(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    _orphan_skill(repo)
    registry = repo / ".agents" / "orchestration"
    registry.mkdir(parents=True, exist_ok=True)
    allowlist = registry / "reachability-allowlist.json"

    allowlist.write_text(
        json.dumps({"entries": [{"id": "skill:orphan-skill", "reason": "legado pré-IMP-0065"}]}),
        encoding="utf-8",
    )
    allowed = ContractEnforcer(repo).audit(scope="docs")
    assert "agents-reachability" not in _ids(allowed)

    allowlist.write_text(json.dumps({"entries": [{"id": "skill:orphan-skill"}]}), encoding="utf-8")
    invalid = ContractEnforcer(repo).audit(scope="docs")
    assert any(v.contract_id == "agents-reachability-allowlist" for v in invalid.violations)


def test_agents_reachability_accepts_referenced_skill(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    _orphan_skill(repo)
    workflows = repo / ".agents" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "demo.md").write_text("Use a skill orphan-skill neste fluxo.\n", encoding="utf-8")

    report = ContractEnforcer(repo).audit(scope="docs")
    assert "agents-reachability" not in _ids(report)


# --- robustez e wiring ------------------------------------------------------


def test_git_timeout_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _git_repo(tmp_path)

    def _timeout(*args: object, **kwargs: object) -> object:
        raise subprocess.TimeoutExpired("git", 15)

    monkeypatch.setattr("corporate_engineer.quality.contract_enforcer.subprocess.run", _timeout)
    report = ContractEnforcer(repo).audit(scope="commit")

    assert report.passed is False
    assert any(
        v.contract_id == "git-availability" and v.severity == ContractSeverity.BLOCK
        for v in report.violations
    )


def test_concurrent_audits_are_thread_safe(tmp_path: Path) -> None:
    repo = _git_repo(tmp_path)
    _record_state(repo, "feat/IMP-0065-contracts")
    enforcer = ContractEnforcer(repo)

    with ThreadPoolExecutor(max_workers=8) as pool:
        reports = list(pool.map(lambda _: enforcer.audit(scope="all"), range(8)))

    assert len(reports) == 8
    assert {report.workspace_root for report in reports} == {str(repo.resolve())}


def test_cli_and_mcp_expose_contracts_audit() -> None:
    import argparse

    from corporate_engineer.cli.commands.quality import register_audit_parser
    from corporate_engineer.mcp.tool_specs import TOOL_SPECS

    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")
    register_audit_parser(subparsers)
    args = parser.parse_args(["audit", "--contracts", "--contracts-scope", "stop"])
    assert args.contracts is True
    assert args.contracts_scope == "stop"

    spec = next(s for s in TOOL_SPECS if s.name == "contracts_audit")
    assert spec.mutating is False
    assert "workspace_path" in spec.input_schema["properties"]


def test_contract_dto_defaults() -> None:
    violation = ContractViolation(contract_id="x", severity=ContractSeverity.BLOCK, detail="d")
    assert violation.remediation == ""
    report = ContractAuditReport(
        workspace_root=".",
        passed=True,
        violations=[violation],
        checked_contracts=["x"],
        duration_ms=0.0,
    )
    assert report.timestamp
