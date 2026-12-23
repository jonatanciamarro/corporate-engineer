"""
Shift-Left TDD suite for IMP-0057 / ADR-050:
Comando Universal /sysinit & Wake-Up Real Multi-Harness.

Covers:
1. Frozen Pydantic v2 DTO contracts (SysInitProbeStatus, SysInitCheckResult, SysInitReport).
2. Real 6-probe wake-up engine (state/git drift, EnvironmentDoctor, ONNX NLI inference,
   MCP stdio handshake, fast secret/wiring gate, multi-harness adapters).
3. Privilege boundary: CLI `sysinit` runs SAFE_LOCAL `fix=True` by default while MCP
   `sysinit_probe` enforces `mutating=False` (`fix=False`) and workspace path confinement.
4. Chaos Matrix:
   - CHAOS-001 (VULN-001): 8-thread concurrent `UniversalSysInitEngine.run()` with isolated ContextVars.
   - CHAOS-002: Hanging MCP probe subprocess exceeding timeout is terminated cleanly (process tree)
     and degrades honestly without stalling.
5. 6-link auto-wiring (`__all__`, CLI parser/main, PromptRefiner non-bypass, MCP LIVE_MCP reachability)
   and multi-harness adapters (Antigravity, OpenCode, Claude Code, Codex, Gemini CLI).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from pydantic import ValidationError

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def _call_mcp_tool(server: Any, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    response = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    assert response is not None
    result = response["result"]
    assert result["isError"] is False, f"MCP tool '{name}' failed: {result}"
    payload = json.loads(result["content"][0]["text"])
    assert isinstance(payload, dict)
    return payload


def test_sysinit_dto_contracts_frozen() -> None:
    """SysInit DTO contracts must inherit _FrozenDTO and reject in-place mutation."""
    from corporate_engineer.models import (
        SysInitCheckResult,
        SysInitProbeStatus,
        SysInitReport,
    )

    check = SysInitCheckResult(
        probe_id="environment_doctor",
        name="Environment Doctor",
        status=SysInitProbeStatus.PASS,
        duration_ms=12.5,
        detail="5/5 checks passed",
        evidence={"checks": 5},
    )
    assert check.status == SysInitProbeStatus.PASS
    with pytest.raises(ValidationError):
        check.status = SysInitProbeStatus.FAIL  # type: ignore[misc]

    report = SysInitReport(
        workspace_root=str(WORKSPACE_ROOT),
        overall_status="READY",
        active_branch="feat/IMP-0057-universal-sysinit",
        state_branch="feat/IMP-0057-universal-sysinit",
        state_md_synced=True,
        checks=[check],
        mcp_handshake_ok=True,
        mcp_tools_count=21,
        expected_mcp_tools_count=21,
    )
    assert report.overall_status == "READY"
    with pytest.raises(ValidationError):
        report.overall_status = "DEGRADED"  # type: ignore[misc]

    copied = report.model_copy(update={"overall_status": "REMEDIATED", "auto_fixed_count": 1})
    assert copied.auto_fixed_count == 1
    assert report.auto_fixed_count == 0


def test_sysinit_detects_state_drift_and_onnx_fallback_honestly(tmp_path: Path) -> None:
    """Engine must detect stale state.md vs live git branch and report ONNX fallback honestly."""
    from corporate_engineer.models import SysInitProbeStatus
    from corporate_engineer.orchestrator.sysinit import UniversalSysInitEngine

    (tmp_path / "src" / "corporate_engineer").mkdir(parents=True)
    (tmp_path / "tests").mkdir(parents=True)
    (tmp_path / "state.md").write_text(
        "| **Branch Ativa** | `main` | stale |\n",
        encoding="utf-8",
    )

    fake_git_calls = [
        (0, "feat/other-branch\n", ""),  # rev-parse --abbrev-ref HEAD
        (0, " M state.md\n", ""),  # git status --porcelain
        (0, "0\t1\n", ""),  # git rev-list --left-right --count
    ]

    with (
        patch(
            "corporate_engineer.orchestrator.sysinit.run_git_command", side_effect=fake_git_calls
        ),
        patch(
            "corporate_engineer.orchestrator.sysinit._probe_mcp_stdio_handshake",
            return_value=(True, ["sysinit_probe", "env_doctor"], "MCP handshake OK (2 tools)"),
        ),
    ):
        engine = UniversalSysInitEngine(workspace_root=tmp_path)
        report = engine.run(fix=False, use_cache=False)

    assert report.active_branch == "feat/other-branch"
    assert report.state_branch == "main"
    assert report.state_md_synced is False
    assert report.git_dirty_count == 1
    assert report.onnx_probe_fallback != ""  # tmp_path has no models/ -> explicit fallback
    by_id = {c.probe_id: c for c in report.checks}
    assert by_id["state_and_git"].status == SysInitProbeStatus.WARN
    assert by_id["onnx_nli_probe"].status == SysInitProbeStatus.WARN
    assert report.overall_status == "DEGRADED"


def test_sysinit_handles_git_error_without_silent_main_fallback(tmp_path: Path) -> None:
    """Git failure (e.g. dubious ownership / non-git dir) must not silently claim branch 'main'."""
    from corporate_engineer.models import SysInitProbeStatus
    from corporate_engineer.orchestrator.sysinit import UniversalSysInitEngine

    (tmp_path / "state.md").write_text("| **Branch Ativa** | `main` | ok |\n", encoding="utf-8")

    with (
        patch(
            "corporate_engineer.orchestrator.sysinit.run_git_command",
            return_value=(128, "", "fatal: detected dubious ownership in repository"),
        ),
        patch(
            "corporate_engineer.orchestrator.sysinit._probe_mcp_stdio_handshake",
            return_value=(True, ["sysinit_probe"], "MCP handshake OK"),
        ),
    ):
        report = UniversalSysInitEngine(workspace_root=tmp_path).run(fix=False, use_cache=False)

    assert report.active_branch != "main"
    assert report.state_md_synced is False
    by_id = {c.probe_id: c for c in report.checks}
    assert by_id["state_and_git"].status in (SysInitProbeStatus.WARN, SysInitProbeStatus.FAIL)
    assert "dubious ownership" in by_id["state_and_git"].detail


def test_sysinit_cli_and_mcp_probe_privilege_separation(tmp_path: Path) -> None:
    """CLI sysinit allows SAFE_LOCAL fix=True while MCP sysinit_probe forces fix=False."""
    from corporate_engineer.cli.commands.sysinit import handle_sysinit, register_sysinit_parser
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer
    from corporate_engineer.mcp.tool_specs import TOOL_SPECS

    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")
    sys_parser = register_sysinit_parser(subparsers)
    parsed_default = sys_parser.parse_args([])
    assert parsed_default.fix is True

    parsed_no_fix = sys_parser.parse_args(["--no-fix", "--skip-mcp-probe", "--format", "json"])
    assert parsed_no_fix.fix is False
    assert parsed_no_fix.skip_mcp_probe is True

    specs = {spec.name: spec for spec in TOOL_SPECS}
    assert "sysinit_probe" in specs
    assert specs["sysinit_probe"].mutating is False

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)
    listed = {tool["name"] for tool in server.list_tools()}
    assert "sysinit_probe" in listed

    # Traversal attempt in workspace_path override must fail closed
    bad_resp = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 9,
            "method": "tools/call",
            "params": {"name": "sysinit_probe", "arguments": {"workspace_path": "../../outside"}},
        }
    )
    assert bad_resp is not None
    assert bad_resp["result"]["isError"] is True

    observed_fix_flags: list[bool] = []

    def _fake_run(self: Any, *, fix: bool = True, **kwargs: Any) -> Any:
        from corporate_engineer.models import SysInitReport

        observed_fix_flags.append(fix)
        return SysInitReport(workspace_root=str(self.workspace_root), overall_status="READY")

    with patch("corporate_engineer.orchestrator.sysinit.UniversalSysInitEngine.run", _fake_run):
        _call_mcp_tool(server, "sysinit_probe", {"fix": True, "skip_mcp_probe": True})
        assert observed_fix_flags == [False]

        rc = handle_sysinit(
            argparse.Namespace(
                workspace=str(tmp_path),
                fix=True,
                no_cache=False,
                skip_mcp_probe=True,
                timeout=5.0,
                format="json",
                output=None,
            )
        )
        assert rc == 0
        assert observed_fix_flags == [False, True]


def test_sysinit_detects_stale_mcp_tool_catalog(tmp_path: Path) -> None:
    """Handshake probe must detect when exposed tools omit expected tools like sysinit_probe."""
    from corporate_engineer.models import SysInitProbeStatus
    from corporate_engineer.orchestrator.sysinit import UniversalSysInitEngine

    with (
        patch(
            "corporate_engineer.orchestrator.sysinit.run_git_command",
            return_value=(0, "main\n", ""),
        ),
        patch(
            "corporate_engineer.orchestrator.sysinit._probe_mcp_stdio_handshake",
            return_value=(True, ["blast_radius", "eval_scorecard"], "Handshake ok (2 tools)"),
        ),
    ):
        report = UniversalSysInitEngine(workspace_root=tmp_path).run(fix=False, use_cache=False)

    by_id = {c.probe_id: c for c in report.checks}
    assert report.mcp_handshake_ok is True
    assert report.mcp_tools_count == 2
    assert report.expected_mcp_tools_count >= 20
    assert by_id["mcp_stdio_handshake"].status == SysInitProbeStatus.WARN
    assert "stale" in by_id["mcp_stdio_handshake"].detail.lower()


def test_chaos_vuln_001_concurrent_sysinit_runs_thread_safe(tmp_path: Path) -> None:
    """CHAOS-001 (VULN-001): 8 concurrent threads must complete cleanly under RLock & ContextVar."""
    from corporate_engineer.orchestrator.sysinit import UniversalSysInitEngine
    from corporate_engineer.telemetry.fallback import capture_fallback_events

    (tmp_path / "state.md").write_text("| **Branch Ativa** | `main` | ok |\n", encoding="utf-8")
    engine = UniversalSysInitEngine(workspace_root=tmp_path)

    def _worker() -> tuple[str, int]:
        with capture_fallback_events() as local_events:
            rep = engine.run(fix=False, use_cache=True, skip_mcp_probe=True)
            return rep.overall_status, len(local_events)

    with (
        patch(
            "corporate_engineer.orchestrator.sysinit.run_git_command",
            return_value=(0, "main\n", ""),
        ),
        concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool,
    ):
        results = list(pool.map(lambda _: _worker(), range(8)))

    assert len(results) == 8
    assert all(status in {"READY", "DEGRADED", "REMEDIATED"} for status, _ in results)
    assert all(count == results[0][1] for _, count in results)


def test_chaos_002_mcp_handshake_timeout_kills_process_tree_and_degrades_honestly(
    tmp_path: Path,
) -> None:
    """CHAOS-002: Hanging MCP subprocess must be terminated in finally without zombied wait."""
    from corporate_engineer.models import SysInitProbeStatus
    from corporate_engineer.orchestrator.sysinit import (
        UniversalSysInitEngine,
        _probe_mcp_stdio_handshake,
    )

    sleeper_cmd = [sys.executable, "-c", "import time; time.sleep(30)"]
    ok, tools, detail = _probe_mcp_stdio_handshake(
        workspace_root=tmp_path,
        timeout_seconds=0.35,
        command_override=sleeper_cmd,
    )
    assert ok is False
    assert tools == []
    assert "timeout" in detail.lower()

    with (
        patch(
            "corporate_engineer.orchestrator.sysinit.run_git_command",
            return_value=(0, "main\n", ""),
        ),
        patch(
            "corporate_engineer.orchestrator.sysinit._probe_mcp_stdio_handshake",
            return_value=(ok, tools, detail),
        ),
    ):
        report = UniversalSysInitEngine(workspace_root=tmp_path).run(fix=False, use_cache=False)

    by_id = {c.probe_id: c for c in report.checks}
    assert by_id["mcp_stdio_handshake"].status == SysInitProbeStatus.FAIL
    assert report.mcp_handshake_ok is False
    assert report.overall_status == "DEGRADED"


def test_sysinit_prompt_refiner_no_bypass_and_auto_wiring() -> None:
    """Verify 6-link auto-wiring: __all__, CLI, PromptRefiner (no short bypass), LIVE_MCP."""
    import corporate_engineer
    import corporate_engineer.orchestrator as orch_pkg
    from corporate_engineer.cli.main import _DISPATCH_MAP
    from corporate_engineer.cli.parser import build_parser
    from corporate_engineer.orchestrator.sysinit import UniversalSysInitEngine
    from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner
    from corporate_engineer.quality.wiring_auditor import RuntimeReachabilityAudit

    assert corporate_engineer.UniversalSysInitEngine is UniversalSysInitEngine
    assert orch_pkg.UniversalSysInitEngine is UniversalSysInitEngine

    assert "sysinit" in _DISPATCH_MAP
    parser = build_parser()
    parsed = parser.parse_args(["sysinit", "--no-fix", "--format", "json"])
    assert parsed.command == "sysinit"

    refiner = ContextAwarePromptRefiner(workspace_path=WORKSPACE_ROOT)
    assert "sysinit" in refiner.DOMAIN_KEYWORDS
    bypassed, _ = refiner.should_bypass("/sysinit")
    assert bypassed is False
    assert refiner.detect_domain("/sysinit") == "sysinit"

    reach = RuntimeReachabilityAudit(workspace_root=WORKSPACE_ROOT).run()
    assert reach.passed is True
    assert "corporate_engineer.orchestrator.sysinit" in reach.live_mcp_modules
    assert "corporate_engineer.orchestrator.sysinit" not in reach.cli_only_modules
    assert "corporate_engineer.orchestrator.sysinit" not in reach.orphan_modules


def test_sysinit_multi_harness_adapters_and_registry_wiring() -> None:
    """Verify multi-harness /sysinit entrypoints exist and keep governance clean."""
    adapter_files = [
        WORKSPACE_ROOT / ".agents" / "workflows" / "sysinit.md",
        WORKSPACE_ROOT / ".opencode" / "commands" / "sysinit.md",
        WORKSPACE_ROOT / ".claude" / "commands" / "sysinit.md",
        WORKSPACE_ROOT / "CLAUDE.md",
        WORKSPACE_ROOT / "AGENTS.md",
        WORKSPACE_ROOT / "GEMINI.md",
    ]
    for path in adapter_files:
        assert path.is_file(), f"Missing multi-harness sysinit artifact: {path}"
        content = path.read_text(encoding="utf-8")
        assert "/sysinit" in content or "sysinit" in content, f"{path} does not reference sysinit"
        assert "scripts/hooks/quality-gate.js" not in content
        assert "ecc-agentshield" not in content

    registry_path = WORKSPACE_ROOT / ".agents" / "orchestration" / "workflow-registry.md"
    assert registry_path.is_file()
    registry_text = registry_path.read_text(encoding="utf-8")
    assert "`sysinit`" in registry_text
    assert ".claude/commands/sysinit.md" in registry_text


def test_sysinit_real_workspace_smoke() -> None:
    """Live smoke execution against workspace verifies MCP handshake and honest ONNX/fallback."""
    import importlib.util

    from corporate_engineer.orchestrator.sysinit import UniversalSysInitEngine

    report = UniversalSysInitEngine(workspace_root=WORKSPACE_ROOT, probe_timeout_seconds=12.0).run(
        fix=False,
        use_cache=False,
        skip_mcp_probe=False,
    )
    assert report.mcp_handshake_ok is True
    assert "sysinit_probe" in report.mcp_tool_names
    assert report.mcp_tools_count == report.expected_mcp_tools_count

    has_local_onnx = (
        importlib.util.find_spec("onnxruntime") is not None
        and (WORKSPACE_ROOT / "models" / "model_int8.onnx").is_file()
        and (WORKSPACE_ROOT / "models" / "tokenizer.json").is_file()
    )
    if has_local_onnx:
        assert report.onnx_probe_engine == "onnx-nli"
        assert report.onnx_probe_fallback == ""
    else:
        assert report.onnx_probe_engine == "heuristic-fallback"
        assert report.onnx_probe_fallback != ""

    assert len(report.checks) == 7
    assert "swarm_llm" in {check.probe_id for check in report.checks}
    assert "READY" in UniversalSysInitEngine.format_text(report) or report.overall_status in {
        "READY",
        "DEGRADED",
    }


def test_sysinit_cross_platform_popen_kwargs_without_windows_only_attr(tmp_path: Path) -> None:
    """_build_mcp_popen_kwargs must handle POSIX and Windows safely without bare Linux-failing attrs."""
    from corporate_engineer.orchestrator.sysinit import _build_mcp_popen_kwargs

    posix_kwargs = _build_mcp_popen_kwargs(tmp_path, {"PATH": "/usr/bin"}, is_windows=False)
    assert posix_kwargs["start_new_session"] is True
    assert "creationflags" not in posix_kwargs

    win_kwargs = _build_mcp_popen_kwargs(tmp_path, {"PATH": "C:\\Windows"}, is_windows=True)
    assert "start_new_session" not in win_kwargs
    assert isinstance(win_kwargs.get("creationflags", 0), int)

    src_text = (
        WORKSPACE_ROOT / "src" / "corporate_engineer" / "orchestrator" / "sysinit.py"
    ).read_text(encoding="utf-8")
    assert "subprocess.CREATE_NEW_PROCESS_GROUP" not in src_text
