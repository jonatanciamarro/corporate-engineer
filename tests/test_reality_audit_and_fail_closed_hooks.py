"""Shift-Left TDD: auditoria anti-teatro (Sprint 1 / IMP-0058).

Cobre a rigidez do CapabilityWiringAuditor (evidencia real de teste, nao mera
mencao) e a populacao de orphan_symbols.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def _make_workspace(tmp_path: Path, test_source: str) -> Path:
    package = tmp_path / "src" / "corporate_engineer"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(
        '__all__ = ["alpha"]\nfrom .foo import alpha\n', encoding="utf-8"
    )
    (package / "foo.py").write_text("def alpha() -> int:\n    return 1\n", encoding="utf-8")
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_foo.py").write_text(test_source, encoding="utf-8")
    return tmp_path


def _audit(workspace: Path, monkeypatch: pytest.MonkeyPatch):
    from corporate_engineer.quality.wiring_auditor import CapabilityWiringAuditor

    auditor = CapabilityWiringAuditor(workspace_root=workspace)
    monkeypatch.setattr(auditor, "_audit_cli_command_wiring", lambda: ([], []))
    monkeypatch.setattr(auditor, "_audit_refiner_domain_keywords", lambda: ([], []))
    return auditor.audit()


def test_wiring_requires_real_test_reference_not_just_test_defs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file named test_foo.py with a test def but no import must NOT count as coverage."""
    workspace = _make_workspace(tmp_path, "def test_placeholder():\n    assert True\n")
    report = _audit(workspace, monkeypatch)
    assert "src/corporate_engineer/foo.py" in report.missing_test_modules


def test_wiring_accepts_imported_module(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    workspace = _make_workspace(
        tmp_path,
        "from corporate_engineer.foo import alpha\n\ndef test_alpha():\n    assert alpha() == 1\n",
    )
    report = _audit(workspace, monkeypatch)
    assert "src/corporate_engineer/foo.py" not in report.missing_test_modules


def test_wiring_populates_orphan_symbols(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Exported symbols never referenced by any test must surface as orphans."""
    workspace = _make_workspace(tmp_path, "def test_placeholder():\n    assert True\n")
    report = _audit(workspace, monkeypatch)
    assert any("foo.py:alpha" in orphan for orphan in report.orphan_symbols)


# --- RealityAuditEngine & wiring ---------------------------------------------


def test_reality_audit_contracts_frozen() -> None:
    from corporate_engineer.models import (
        RealityAuditReport,
        RealityCheckResult,
        RealityClassification,
        RealityProbeStatus,
    )

    check = RealityCheckResult(
        probe_id="p",
        harness="all",
        capability="c",
        status=RealityProbeStatus.PASS,
        classification=RealityClassification.REAL_ENFORCED,
    )
    with pytest.raises(ValidationError):
        check.status = RealityProbeStatus.FAIL  # type: ignore[misc]

    report = RealityAuditReport(workspace_root=".", passed=True, checks=[check])
    assert report.checks[0].probe_id == "p"


def test_reality_audit_real_workspace_passes() -> None:
    from corporate_engineer.quality.reality_auditor import RealityAuditEngine

    report = RealityAuditEngine(workspace_root=WORKSPACE_ROOT).run()
    not_passing = [
        (c.probe_id, c.status.value, c.detail) for c in report.checks if c.status.value != "PASS"
    ]
    assert report.passed, not_passing
    assert report.classification_counts.get("REAL_ENFORCED", 0) >= 5
    assert report.classification_counts.get("DETERMINISTIC_PROXY", 0) >= 1
    assert report.cosmetic_capabilities == []


def test_reality_audit_flags_empty_workspace(tmp_path: Path) -> None:
    from corporate_engineer.quality.reality_auditor import RealityAuditEngine

    report = RealityAuditEngine(workspace_root=tmp_path).run()
    assert report.passed is False
    failed = {c.probe_id for c in report.checks if c.status.value == "FAIL"}
    assert "harness_opencode" in failed
    assert "stop_turnover_gate" in failed
    assert "lifecycle hooks" in report.cosmetic_capabilities


def test_reality_audit_cli_and_mcp_wiring() -> None:
    from corporate_engineer.cli.parser import build_parser
    from corporate_engineer.mcp.tool_specs import TOOL_SPECS

    args = build_parser().parse_args(["audit", "--reality"])
    assert args.reality is True
    spec = next(s for s in TOOL_SPECS if s.name == "reality_audit")
    assert spec.mutating is False


def test_prompt_refiner_maps_reality_domain() -> None:
    from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner

    domain = ContextAwarePromptRefiner.DOMAIN_KEYWORDS["reality"]
    assert "src/corporate_engineer/quality/reality_auditor.py" in domain["modules"]


def test_chaos_001_concurrent_reality_audit_is_thread_safe() -> None:
    """CHAOS-001: 8 concurrent audits must not corrupt shared state."""
    import concurrent.futures

    from corporate_engineer.quality.reality_auditor import RealityAuditEngine

    engine = RealityAuditEngine(workspace_root=WORKSPACE_ROOT)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        reports = list(pool.map(lambda _: engine.run(), range(8)))

    assert all(report.passed for report in reports)
    assert all(report.classification_counts.get("REAL_ENFORCED", 0) >= 5 for report in reports)
    assert all(report.cosmetic_capabilities == [] for report in reports)


# --- CHAOS matrix (plan IMP-0058 section 4) ----------------------------------


def _load_module(relative: str, name: str):
    import importlib.util

    path = WORKSPACE_ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _StdinStub:
    def __init__(self, text: str) -> None:
        self._text = text

    def isatty(self) -> bool:
        return False

    def read(self) -> str:
        return self._text


def test_chaos_002_pre_tool_use_fails_closed_on_malformed_json_and_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """CHAOS-002: malformed JSON or an internal crash must deny (escape hatch excepted)."""
    import json
    import sys

    import corporate_engineer.quality.tool_security_guard as guard

    hook = _load_module(
        ".agents/orchestration/hooks/pre_tool_security_guard.py", "corp_pre_guard_chaos"
    )

    monkeypatch.delenv("CORP_HOOK_FAIL_OPEN", raising=False)
    monkeypatch.setattr(sys, "stdin", _StdinStub("{not-json"))
    hook.run_pre_tool_security_guard_hook()
    assert json.loads(capsys.readouterr().out)["decision"] == "deny"

    monkeypatch.setenv("CORP_HOOK_FAIL_OPEN", "1")
    monkeypatch.setattr(sys, "stdin", _StdinStub("{not-json"))
    hook.run_pre_tool_security_guard_hook()
    assert json.loads(capsys.readouterr().out)["decision"] == "allow"

    monkeypatch.delenv("CORP_HOOK_FAIL_OPEN", raising=False)

    def _boom(payload: dict) -> dict:
        raise RuntimeError("guard crashed")

    monkeypatch.setattr(guard, "evaluate_tool_security", _boom)
    monkeypatch.setattr(sys, "stdin", _StdinStub("{}"))
    hook.run_pre_tool_security_guard_hook()
    assert json.loads(capsys.readouterr().out)["decision"] == "deny"


def test_chaos_003_reality_audit_mcp_readonly_and_path_confined(tmp_path: Path) -> None:
    """CHAOS-003: the MCP tool never mutates the workspace and rejects traversal."""
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)

    def _call(arguments: dict) -> dict:
        response = server.handle_request(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "reality_audit", "arguments": arguments},
            }
        )
        assert response is not None
        return response["result"]

    before = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*"))
    assert _call({"workspace_path": "."})["isError"] is False
    after = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*"))
    assert before == after, "reality_audit mutated the workspace"

    escaped = _call({"workspace_path": "../.."})
    assert escaped["isError"] is True
    assert "traversal" in escaped["content"][0]["text"].lower()


def test_chaos_004_hook_subprocess_timeout_terminates_cleanly_and_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CHAOS-004: a hung hook must fail closed on PreToolUse and never block Stop."""
    import json
    import subprocess

    adapter = _load_module(".agents/orchestration/hooks/harness_hook.py", "corp_harness_chaos")

    def _timeout(*args: object, **kwargs: object) -> object:
        raise subprocess.TimeoutExpired("run_hook.py", 30)

    monkeypatch.setattr(adapter.subprocess, "run", _timeout)
    monkeypatch.delenv("CORP_HOOK_FAIL_OPEN", raising=False)

    raw = adapter.build_output(
        {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {}},
        "pre_tool_security_guard",
    )
    assert raw is not None
    assert json.loads(raw)["hookSpecificOutput"]["permissionDecision"] == "deny"

    assert adapter.build_output({"hook_event_name": "Stop"}, "session_turnover_gate") is None, (
        "Stop must not block on a dead hook (loop would never terminate)"
    )


def test_chaos_004_run_hook_forwarding_timeout_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CHAOS-004: run_hook.py kills a hung forwarded subprocess and returns failure."""
    import subprocess
    import sys

    runner = _load_module(".agents/orchestration/hooks/run_hook.py", "corp_run_hook_chaos")

    monkeypatch.setattr(runner, "get_venv_python", lambda root: Path("Z:/other/python.exe"))

    def _timeout(*args: object, **kwargs: object) -> object:
        raise subprocess.TimeoutExpired("hook", 5)

    monkeypatch.setattr(runner.subprocess, "run", _timeout)
    monkeypatch.setattr(sys, "argv", ["run_hook.py", "pre_tool_security_guard"])
    assert runner.main() == 1


def test_chaos_005_multiedit_secret_blocked_and_stop_hook_propagates_warnings() -> None:
    """CHAOS-005: every MultiEdit edit is scanned and the Stop verdict is delivered."""
    from corporate_engineer.quality.tool_security_guard import evaluate_tool_security

    adapter = _load_module(".agents/orchestration/hooks/harness_hook.py", "corp_harness_chaos_5")
    synthetic_secret = "AKIA" + "IOSFODNN7EXAMPLE"
    normalized = adapter.normalize_payload(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "MultiEdit",
            "tool_input": {
                "file_path": "src/x.py",
                "edits": [
                    {"old_string": "a", "new_string": "SAFE"},
                    {"old_string": "b", "new_string": f"AWS = '{synthetic_secret}'"},
                ],
            },
        }
    )
    assert evaluate_tool_security(normalized)["decision"] == "deny"

    stop = _load_module(".agents/orchestration/hooks/session_turnover_gate.py", "corp_stop_chaos")
    warning = stop.build_turnover_verdict(
        quality_failures=[],
        dirty_count=2,
        state_branch="main",
        active_branch="feat/x",
        unpushed_count=1,
        stop_hook_active=False,
    )
    message = warning["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "state.md" in message and "push" in message

    blocked = stop.build_turnover_verdict(
        quality_failures=["secret_scan reprovado"],
        dirty_count=0,
        state_branch="",
        active_branch="",
        unpushed_count=0,
        stop_hook_active=False,
    )
    assert blocked["decision"] == "block"
