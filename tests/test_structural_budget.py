"""
Shift-Left TDD suite for IMP-0069 / ADR-061:
- Structural budget DTOs (`_FrozenDTO`) and severity-driven `passed` contract.
- AST measurement of file/function/class budgets with WARN/FAIL thresholds.
- Ratchet baseline: known violations frozen, growth fails, stale entries warn.
- Kill switch `CORP_STRUCTURAL_BUDGET=off`.
- 6 elos: QualityGateRunner, CLI `audit --structure`, MCP read-only `structure_audit`,
  refiner domain mapping, exports and the ruff complexity ratchet configuration.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def _write_module(
    path: Path,
    *,
    filler_lines: int = 0,
    big_function_lines: int = 0,
    methods: int = 0,
) -> None:
    """Write a synthetic module with controllable structural dimensions."""
    lines = ["# synthetic module for structural budget tests", ""]
    lines += [f"VALUE_{index} = {index}" for index in range(filler_lines)]
    if big_function_lines:
        lines.append("def big_function():")
        lines += ["    pass"] * big_function_lines
    if methods:
        lines.append("class BigClass:")
        for index in range(methods):
            lines += [f"    def method_{index}(self):", "        return 1"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_structural_budget_dtos_are_frozen_and_severity_drives_passed() -> None:
    from corporate_engineer.models import (
        StructuralBudgetReport,
        StructuralBudgetSeverity,
        StructuralBudgetViolation,
    )

    violation = StructuralBudgetViolation(
        rule="file_loc",
        path="src/god.py",
        measured=900,
        limit=800,
        severity=StructuralBudgetSeverity.FAIL,
    )
    with pytest.raises(ValidationError):
        violation.limit = 900  # type: ignore[misc]

    assert StructuralBudgetReport().passed is True
    warn = violation.model_copy(update={"severity": StructuralBudgetSeverity.WARN})
    assert StructuralBudgetReport(violations=(warn,)).passed is True
    assert StructuralBudgetReport(violations=(violation,)).passed is False


def test_auditor_flags_oversized_file_function_and_class(tmp_path: Path) -> None:
    from corporate_engineer.models import StructuralBudgetSeverity
    from corporate_engineer.quality.structural_budget import StructuralBudgetAuditor

    workspace = tmp_path / "ws"
    _write_module(
        workspace / "src" / "god.py",
        filler_lines=900,
        big_function_lines=130,
        methods=16,
    )
    (workspace / "src" / "small.py").write_text("X = 1\n", encoding="utf-8")

    report = StructuralBudgetAuditor(workspace_root=workspace).run()

    failed_rules = {
        violation.rule
        for violation in report.violations
        if violation.severity is StructuralBudgetSeverity.FAIL
    }
    assert {"file_loc", "function_loc", "class_methods"} <= failed_rules
    assert any(
        violation.rule == "function_loc"
        and violation.symbol == "big_function"
        and violation.measured > violation.limit
        for violation in report.violations
    )
    assert any(
        violation.rule == "class_methods" and violation.symbol == "BigClass"
        for violation in report.violations
    )
    assert report.passed is False
    assert report.files_scanned >= 2


def test_warn_only_file_does_not_fail_the_gate(tmp_path: Path) -> None:
    from corporate_engineer.models import StructuralBudgetSeverity
    from corporate_engineer.quality.structural_budget import StructuralBudgetAuditor

    workspace = tmp_path / "ws"
    _write_module(workspace / "src" / "half_god.py", filler_lines=450)

    report = StructuralBudgetAuditor(workspace_root=workspace).run()

    assert report.passed is True
    assert any(
        violation.rule == "file_loc" and violation.severity is StructuralBudgetSeverity.WARN
        for violation in report.violations
    )


def test_baseline_freezes_known_violations_and_fails_on_growth(tmp_path: Path) -> None:
    from corporate_engineer.quality.structural_budget import StructuralBudgetAuditor

    workspace = tmp_path / "ws"
    target = workspace / "src" / "known_god.py"
    _write_module(target, filler_lines=850)
    baseline = tmp_path / "baseline.json"
    auditor = StructuralBudgetAuditor(workspace_root=workspace, baseline_path=baseline)

    auditor.write_baseline()
    assert baseline.exists()
    assert auditor.run().passed is True

    _write_module(target, filler_lines=900)
    report = auditor.run()
    assert report.passed is False
    assert any(
        violation.rule == "baseline_growth" and violation.measured > violation.limit
        for violation in report.violations
    )


def test_shrunk_file_leaves_stale_baseline_warning(tmp_path: Path) -> None:
    from corporate_engineer.models import StructuralBudgetSeverity
    from corporate_engineer.quality.structural_budget import StructuralBudgetAuditor

    workspace = tmp_path / "ws"
    target = workspace / "src" / "known_god.py"
    _write_module(target, filler_lines=850)
    baseline = tmp_path / "baseline.json"
    auditor = StructuralBudgetAuditor(workspace_root=workspace, baseline_path=baseline)
    auditor.write_baseline()

    _write_module(target, filler_lines=500)
    report = auditor.run()

    assert report.passed is True
    assert any(
        violation.rule == "baseline_stale" and violation.severity is StructuralBudgetSeverity.WARN
        for violation in report.violations
    )


def test_kill_switch_disables_the_audit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from corporate_engineer.quality.structural_budget import StructuralBudgetAuditor

    monkeypatch.setenv("CORP_STRUCTURAL_BUDGET", "off")
    workspace = tmp_path / "ws"
    _write_module(workspace / "src" / "god.py", filler_lines=900)

    report = StructuralBudgetAuditor(workspace_root=workspace).run()

    assert report.passed is True
    assert report.violations == ()


def test_quality_gate_runner_exposes_structure_audit(tmp_path: Path) -> None:
    from corporate_engineer.quality.gate import QualityGateRunner

    _write_module(tmp_path / "src" / "god.py", filler_lines=900)
    runner = QualityGateRunner(project_root=tmp_path)

    failing = runner.run_structure_audit()
    assert failing["passed"] is False
    assert failing["report"]["violations"]

    clean_root = tmp_path / "clean"
    (clean_root / "src").mkdir(parents=True)
    (clean_root / "src" / "ok.py").write_text("X = 1\n", encoding="utf-8")
    assert QualityGateRunner(project_root=clean_root).run_structure_audit()["passed"] is True


def test_cli_audit_structure_flag_wires_the_auditor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from corporate_engineer.cli.main import main as cli_main
    from corporate_engineer.models import StructuralBudgetReport

    class FakeAuditor:
        def __init__(self, workspace_root: Path) -> None:
            self.workspace_root = workspace_root

        def run(self) -> StructuralBudgetReport:
            return StructuralBudgetReport()

    monkeypatch.setattr(
        "corporate_engineer.cli.commands.quality.StructuralBudgetAuditor", FakeAuditor
    )
    rc = cli_main(["audit", "--structure", "--path", str(tmp_path), "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["structure_audit"]["passed"] is True


def test_mcp_server_exposes_read_only_structure_audit(tmp_path: Path) -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)
    tools = {tool["name"]: tool for tool in server.list_tools()}
    assert "structure_audit" in tools
    assert "structure_audit" in server.get_capabilities().registered_tools

    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "structure_audit", "arguments": {}},
    }
    stdin_buf = io.StringIO(json.dumps(request) + "\n")
    stdout_buf = io.StringIO()
    assert server.serve(stdin=stdin_buf, stdout=stdout_buf) == 0
    response = json.loads(stdout_buf.getvalue().splitlines()[0])
    assert response["result"]["isError"] is False
    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload["passed"] is True


def test_exports_refiner_mapping_and_ruff_ratchet_config() -> None:
    import corporate_engineer.quality as quality_pkg
    from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner

    assert hasattr(quality_pkg, "StructuralBudgetAuditor")
    assert "StructuralBudgetAuditor" in quality_pkg.__all__
    assert (
        "src/corporate_engineer/quality/structural_budget.py"
        in ContextAwarePromptRefiner.DOMAIN_KEYWORDS["quality"]["modules"]
    )

    pyproject = (WORKSPACE_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "C901" in pyproject
    assert "PLR0915" in pyproject


def test_real_repo_respects_the_committed_baseline() -> None:
    from corporate_engineer.models import StructuralBudgetSeverity
    from corporate_engineer.quality.structural_budget import StructuralBudgetAuditor

    baseline = WORKSPACE_ROOT / ".agents" / "orchestration" / "structural-budget-baseline.json"
    assert baseline.exists()

    report = StructuralBudgetAuditor(workspace_root=WORKSPACE_ROOT).run()

    failures = [
        violation.model_dump()
        for violation in report.violations
        if violation.severity is StructuralBudgetSeverity.FAIL
    ]
    assert report.passed is True, failures
