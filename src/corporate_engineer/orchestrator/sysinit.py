"""
Universal /sysinit & Multi-Harness Real Wake-Up Engine (IMP-0057 / ADR-050).

Executes real, bounded subsystem probes across Git/state.md synchronization,
EnvironmentDoctor (with SAFE_LOCAL auto-fix on CLI and strict read-only on MCP),
live System-One ONNX NLI micro-inference, JSON-RPC 2.0 MCP stdio handshake with
process-tree cleanup, fast secret/wiring audit, and multi-harness entrypoint parity.
"""

from __future__ import annotations

import concurrent.futures
import contextvars
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from corporate_engineer.models import (
    DoctorCheckStatus,
    EnvironmentDoctorReport,
    SysInitCheckResult,
    SysInitProbeStatus,
    SysInitReport,
)
from corporate_engineer.quality.doctor import EnvironmentDoctor
from corporate_engineer.quality.gate import QualityGateRunner
from corporate_engineer.system_one.nli_engine import (
    _DEFAULT_MODEL_CANDIDATES,
    ONNXNLIDecisionEngine,
)
from corporate_engineer.system_one.router import SystemOneRouter
from corporate_engineer.telemetry.fallback import capture_fallback_events
from corporate_engineer.telemetry.tracer import AgentTracer

__all__ = ["UniversalSysInitEngine"]

_SYSINIT_TRACER = AgentTracer(service_name="corp-pipeline-sysinit")

_EXPECTED_HARNESS_ADAPTERS: tuple[tuple[str, str], ...] = (
    ("Antigravity Workflow", ".agents/workflows/sysinit.md"),
    ("OpenCode Command", ".opencode/commands/sysinit.md"),
    ("Claude Code Command", ".claude/commands/sysinit.md"),
    ("Claude Root Pointer", "CLAUDE.md"),
    ("Codex / Agents Guide", "AGENTS.md"),
    ("Gemini CLI Guide", "GEMINI.md"),
)


def _run_git_command(
    args: list[str],
    *,
    cwd: Path,
    timeout_seconds: float = 3.0,
) -> tuple[int, str, str]:
    """Run a bounded git subprocess with shell=False and explicit timeout capture."""
    try:
        proc = subprocess.run(
            args,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
        )
        return int(proc.returncode), proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"git timeout after {timeout_seconds:.1f}s"
    except OSError as exc:
        return 127, "", f"{type(exc).__name__}: {exc}"


def _terminate_process_tree(proc: subprocess.Popen[str]) -> None:
    """Ensure a subprocess and any child processes (node -> python) are terminated cleanly."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                capture_output=True,
                timeout=3.0,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            pass
    else:
        killpg = getattr(os, "killpg", None)
        getpgid = getattr(os, "getpgid", None)
        sigkill = getattr(signal, "SIGKILL", signal.SIGTERM)
        if callable(killpg) and callable(getpgid):
            try:
                killpg(getpgid(proc.pid), sigkill)
            except OSError:
                pass
    if proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass
    try:
        proc.wait(timeout=2.0)
    except (OSError, subprocess.TimeoutExpired):
        pass


def _resolve_mcp_probe_command(
    workspace_root: Path,
    command_override: list[str] | None,
) -> tuple[list[str], Path, dict[str, str]]:
    """Build command, cwd, and environment for the live MCP stdio handshake probe."""
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONUNBUFFERED", "1")
    src_dir = workspace_root / "src"
    if src_dir.is_dir():
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{src_dir}{os.pathsep}{existing_pp}" if existing_pp else str(src_dir)

    if command_override is not None:
        return list(command_override), workspace_root, env

    mjs_launcher = workspace_root / ".agents" / "plugins" / "corporate-engineer" / "launch_mcp.mjs"
    node_bin = shutil.which("node")
    if node_bin and mjs_launcher.is_file():
        return (
            [
                node_bin,
                str(mjs_launcher),
                "-m",
                "corporate_engineer.cli",
                "mcp",
                "serve",
                "--workspace",
                "../../..",
            ],
            mjs_launcher.parent,
            env,
        )

    venv_win = workspace_root / ".venv" / "Scripts" / "python.exe"
    venv_posix = workspace_root / ".venv" / "bin" / "python"
    py_bin = (
        str(venv_win)
        if venv_win.is_file()
        else (str(venv_posix) if venv_posix.is_file() else sys.executable)
    )
    return (
        [
            py_bin,
            "-m",
            "corporate_engineer.cli",
            "mcp",
            "serve",
            "--workspace",
            str(workspace_root),
        ],
        workspace_root,
        env,
    )


def _build_mcp_popen_kwargs(
    spawn_cwd: Path,
    env: dict[str, str],
    *,
    is_windows: bool | None = None,
) -> dict[str, Any]:
    """Build cross-platform Popen kwargs isolating the child process group."""
    use_windows = (os.name == "nt") if is_windows is None else is_windows
    popen_kwargs: dict[str, Any] = {
        "cwd": str(spawn_cwd),
        "env": env,
        "stdin": subprocess.PIPE,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if use_windows:
        create_group_flag = int(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        if create_group_flag:
            popen_kwargs["creationflags"] = create_group_flag
    else:
        popen_kwargs["start_new_session"] = True
    return popen_kwargs


def _probe_mcp_stdio_handshake(
    workspace_root: Path,
    *,
    timeout_seconds: float = 8.0,
    command_override: list[str] | None = None,
) -> tuple[bool, list[str], str]:
    """Execute a live JSON-RPC 2.0 initialize + tools/list probe over stdio."""
    cmd, spawn_cwd, env = _resolve_mcp_probe_command(workspace_root, command_override)
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "sysinit-probe", "version": "1.0.0"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    payload = "\n".join(json.dumps(item) for item in requests) + "\n"
    popen_kwargs = _build_mcp_popen_kwargs(spawn_cwd, env)

    try:
        proc = subprocess.Popen(cmd, **popen_kwargs)
    except OSError as exc:
        return False, [], f"Failed to spawn MCP server: {type(exc).__name__}: {exc}"

    try:
        stdout, stderr = proc.communicate(input=payload, timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        _terminate_process_tree(proc)
        return False, [], f"MCP stdio handshake timeout after {timeout_seconds:.2f}s"
    finally:
        _terminate_process_tree(proc)

    init_ok = False
    tool_names: list[str] = []
    for raw_line in (stdout or "").splitlines():
        line = raw_line.strip()
        if not line.startswith("{"):
            continue
        try:
            frame = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(frame, dict):
            continue
        if frame.get("id") == 1 and isinstance(frame.get("result"), dict):
            init_ok = bool(frame["result"].get("protocolVersion"))
        elif frame.get("id") == 2 and isinstance(frame.get("result"), dict):
            raw_tools = frame["result"].get("tools", [])
            if isinstance(raw_tools, list):
                tool_names = [
                    str(item["name"])
                    for item in raw_tools
                    if isinstance(item, dict) and isinstance(item.get("name"), str)
                ]

    if init_ok and tool_names:
        return True, tool_names, f"MCP stdio handshake OK ({len(tool_names)} tools)"

    err_tail = " ".join((stderr or "").strip().splitlines()[-3:])[:220]
    if proc.returncode not in (0, None):
        return False, [], f"MCP server exited with code {proc.returncode}: {err_tail}".strip()
    return False, tool_names, f"Incomplete MCP handshake (init_ok={init_ok}): {err_tail}".strip()


def _extract_state_branch(state_file: Path) -> str:
    """Extract recorded Branch Ativa from state.md without calling git."""
    if not state_file.is_file():
        return ""
    try:
        text = state_file.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""
    for line in text.splitlines():
        if not line.strip().startswith("|") or "Branch Ativa" not in line:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2:
            cleaned = re.sub(r"[*_`]", "", cells[1]).strip()
            return " ".join(cleaned.split())
    return ""


class UniversalSysInitEngine:
    """Orchestrates real multi-harness wake-up diagnostics and SAFE_LOCAL remediation."""

    def __init__(
        self,
        workspace_root: str | Path = ".",
        *,
        probe_timeout_seconds: float = 8.0,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.probe_timeout_seconds = max(0.1, float(probe_timeout_seconds))
        self._lock = threading.RLock()

    def _expected_mcp_tools(self) -> list[str]:
        """Load expected read-only MCP tool names from CorporateEngineerMCPServer lazily."""
        from corporate_engineer.mcp.server import CorporateEngineerMCPServer

        server = CorporateEngineerMCPServer(
            workspace_root=self.workspace_root, allow_mutations=False
        )
        return [str(tool["name"]) for tool in server.list_tools()]

    def _probe_state_and_git(self) -> tuple[SysInitCheckResult, dict[str, Any]]:
        t0 = time.perf_counter()
        state_file = self.workspace_root / "state.md"
        state_branch = _extract_state_branch(state_file)

        rc_head, out_head, err_head = _run_git_command(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=self.workspace_root,
        )
        if rc_head != 0:
            err_msg = (err_head or out_head or f"git exit {rc_head}").strip()
            duration_ms = round((time.perf_counter() - t0) * 1000, 2)
            active_branch = f"<git-error:{rc_head}>"
            return (
                SysInitCheckResult(
                    probe_id="state_and_git",
                    name="Git & state.md Continuity",
                    status=SysInitProbeStatus.WARN,
                    duration_ms=duration_ms,
                    detail=f"Git HEAD unavailable: {err_msg}",
                    evidence={"state_branch": state_branch, "git_rc": rc_head},
                    remediation_action="Ensure git repository access / safe.directory is configured",
                ),
                {
                    "active_branch": active_branch,
                    "state_branch": state_branch,
                    "state_md_synced": False,
                    "git_dirty_count": 0,
                    "ahead_behind": "",
                },
            )

        active_branch = out_head.strip()
        if active_branch == "HEAD":
            active_branch = "<detached-HEAD>"

        rc_st, out_st, _ = _run_git_command(
            ["git", "status", "--porcelain"],
            cwd=self.workspace_root,
        )
        dirty_count = len([ln for ln in out_st.splitlines() if ln.strip()]) if rc_st == 0 else 0

        rc_ab, out_ab, _ = _run_git_command(
            ["git", "rev-list", "--left-right", "--count", "HEAD...origin/main"],
            cwd=self.workspace_root,
        )
        ahead_behind = ""
        if rc_ab == 0 and out_ab.strip():
            parts = out_ab.strip().split()
            if len(parts) == 2:
                ahead_behind = f"+{parts[0]}/-{parts[1]} vs origin/main"

        synced = bool(state_branch) and active_branch == state_branch
        issues: list[str] = []
        if not state_file.is_file():
            issues.append("state.md missing")
        elif not synced:
            issues.append(f"state.md lists '{state_branch or 'unset'}' vs HEAD '{active_branch}'")
        if dirty_count > 0:
            issues.append(f"{dirty_count} uncommitted change(s)")

        status = SysInitProbeStatus.PASS if synced and dirty_count == 0 else SysInitProbeStatus.WARN
        detail = (
            f"Branch '{active_branch}' synced with state.md ({ahead_behind or 'local'})"
            if not issues
            else "; ".join(issues)
        )
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        return (
            SysInitCheckResult(
                probe_id="state_and_git",
                name="Git & state.md Continuity",
                status=status,
                duration_ms=duration_ms,
                detail=detail,
                evidence={
                    "active_branch": active_branch,
                    "state_branch": state_branch,
                    "dirty_count": dirty_count,
                    "ahead_behind": ahead_behind,
                },
                remediation_action=(
                    "Review state.md and git status before starting work"
                    if status != SysInitProbeStatus.PASS
                    else ""
                ),
            ),
            {
                "active_branch": active_branch,
                "state_branch": state_branch,
                "state_md_synced": synced,
                "git_dirty_count": dirty_count,
                "ahead_behind": ahead_behind,
            },
        )

    def _probe_doctor(
        self,
        *,
        fix: bool,
        use_cache: bool,
    ) -> tuple[SysInitCheckResult, EnvironmentDoctorReport]:
        t0 = time.perf_counter()
        with self._lock:
            doctor = EnvironmentDoctor(workspace_root=self.workspace_root)
            doc_report = doctor.run(fix=fix, use_cache=use_cache)

        if doc_report.overall_status == "DEGRADED":
            status = SysInitProbeStatus.FAIL
        elif doc_report.auto_fixed_count > 0:
            status = SysInitProbeStatus.FIXED
        elif any(c.status == DoctorCheckStatus.WARN for c in doc_report.checks):
            status = SysInitProbeStatus.WARN
        else:
            status = SysInitProbeStatus.PASS

        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        pending = [*doc_report.pending_safe_fixes, *doc_report.pending_system_mutations]
        detail = (
            f"Doctor {doc_report.overall_status} "
            f"(fixed={doc_report.auto_fixed_count}, checks={len(doc_report.checks)})"
        )
        return (
            SysInitCheckResult(
                probe_id="environment_doctor",
                name="Environment Doctor",
                status=status,
                duration_ms=duration_ms,
                detail=detail,
                evidence={
                    "overall_status": doc_report.overall_status,
                    "auto_fixed_count": doc_report.auto_fixed_count,
                },
                remediation_action="; ".join(pending),
            ),
            doc_report,
        )

    def _probe_onnx_nli(self) -> tuple[SysInitCheckResult, str, str]:
        t0 = time.perf_counter()
        model_path = self.workspace_root / _DEFAULT_MODEL_CANDIDATES[0]
        for rel_candidate in _DEFAULT_MODEL_CANDIDATES:
            resolved = self.workspace_root / rel_candidate
            if resolved.exists():
                model_path = resolved
                break

        with self._lock, capture_fallback_events() as fallbacks:
            nli_engine = ONNXNLIDecisionEngine(
                model_path=model_path,
                fallback_to_heuristic=True,
                workspace_root=self.workspace_root,
            )
            router = SystemOneRouter(engine=nli_engine, workspace_root=self.workspace_root)
            decision = router.assess_risk("fix bug in mcp server")

        engine_name = decision.engine_name or "unknown"
        fallback_reasons: list[str] = []
        if decision.fallback_reason:
            fallback_reasons.append(decision.fallback_reason)
        for ev in fallbacks:
            if ev.reason and ev.reason not in fallback_reasons:
                fallback_reasons.append(ev.reason)

        fallback_summary = "; ".join(fallback_reasons)
        is_neural_ok = engine_name == "onnx-nli" and not fallback_summary
        status = SysInitProbeStatus.PASS if is_neural_ok else SysInitProbeStatus.WARN
        detail = (
            f"ONNX NLI live inference OK (prob={decision.probability:.2f})"
            if is_neural_ok
            else f"Degraded to {engine_name}: {fallback_summary or 'non-ONNX engine active'}"
        )
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        return (
            SysInitCheckResult(
                probe_id="onnx_nli_probe",
                name="System-One ONNX NLI Inference",
                status=status,
                duration_ms=duration_ms,
                detail=detail,
                evidence={
                    "engine_name": engine_name,
                    "probability": decision.probability,
                    "fallback_count": len(fallbacks),
                },
                remediation_action=(
                    "Run `corporate-engineer doctor --fix` and ensure models/model_int8.onnx + tokenizer.json"
                    if not is_neural_ok
                    else ""
                ),
            ),
            engine_name,
            fallback_summary,
        )

    def _probe_mcp_handshake(
        self,
        *,
        skip_mcp_probe: bool,
        expected_tools: list[str],
    ) -> tuple[SysInitCheckResult, bool, list[str]]:
        t0 = time.perf_counter()
        if skip_mcp_probe:
            duration_ms = round((time.perf_counter() - t0) * 1000, 2)
            return (
                SysInitCheckResult(
                    probe_id="mcp_stdio_handshake",
                    name="MCP Server Stdio Handshake",
                    status=SysInitProbeStatus.SKIPPED,
                    duration_ms=duration_ms,
                    detail="Skipped by --skip-mcp-probe flag",
                    evidence={"expected_tools_count": len(expected_tools)},
                ),
                False,
                [],
            )

        ok, tools, detail = _probe_mcp_stdio_handshake(
            self.workspace_root,
            timeout_seconds=self.probe_timeout_seconds,
        )
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        if not ok:
            return (
                SysInitCheckResult(
                    probe_id="mcp_stdio_handshake",
                    name="MCP Server Stdio Handshake",
                    status=SysInitProbeStatus.FAIL,
                    duration_ms=duration_ms,
                    detail=detail,
                    evidence={"expected_tools_count": len(expected_tools)},
                    remediation_action="Inspect .agents/plugins/corporate-engineer/launch_mcp.mjs and .venv",
                ),
                False,
                tools,
            )

        missing_tools = sorted(set(expected_tools) - set(tools))
        if missing_tools or len(tools) < len(expected_tools):
            stale_msg = (
                f"MCP catalog appears stale ({len(tools)}/{len(expected_tools)} tools; "
                f"missing={','.join(missing_tools[:4])})"
            )
            return (
                SysInitCheckResult(
                    probe_id="mcp_stdio_handshake",
                    name="MCP Server Stdio Handshake",
                    status=SysInitProbeStatus.WARN,
                    duration_ms=duration_ms,
                    detail=stale_msg,
                    evidence={
                        "tools_count": len(tools),
                        "expected_tools_count": len(expected_tools),
                        "missing_tools": missing_tools,
                    },
                    remediation_action="Restart harness MCP server so updated tool catalog loads",
                ),
                True,
                tools,
            )

        return (
            SysInitCheckResult(
                probe_id="mcp_stdio_handshake",
                name="MCP Server Stdio Handshake",
                status=SysInitProbeStatus.PASS,
                duration_ms=duration_ms,
                detail=f"{detail} (parity {len(tools)}/{len(expected_tools)})",
                evidence={
                    "tools_count": len(tools),
                    "expected_tools_count": len(expected_tools),
                },
            ),
            True,
            tools,
        )

    def _probe_fast_quality_gate(self) -> SysInitCheckResult:
        t0 = time.perf_counter()
        runner = QualityGateRunner(project_root=self.workspace_root)
        secret_res = runner.run_secret_scan()
        wiring_res = runner.run_wiring_audit(strict_reachability=False)

        secret_ok = bool(secret_res.get("passed", False))
        wiring_ok = bool(wiring_res.get("passed", False))
        passed = secret_ok and wiring_ok
        duration_ms = round((time.perf_counter() - t0) * 1000, 2)

        if passed:
            detail = "Secret scan (0 leaks) & AST wiring audit PASS (fast gate, no pytest)"
            status = SysInitProbeStatus.PASS
            action = ""
        else:
            problems: list[str] = []
            if not secret_ok:
                problems.append(
                    f"secret_scan failed ({len(secret_res.get('findings', []))} findings)"
                )
            if not wiring_ok:
                problems.append("wiring_audit failed")
            detail = "; ".join(problems)
            status = SysInitProbeStatus.FAIL
            action = "Run `corporate-engineer audit --wiring --strict` to inspect failures"

        return SysInitCheckResult(
            probe_id="fast_quality_gate",
            name="Fast Quality Gate (Secrets & Wiring)",
            status=status,
            duration_ms=duration_ms,
            detail=detail,
            evidence={"secret_scan_passed": secret_ok, "wiring_passed": wiring_ok},
            remediation_action=action,
        )

    def _probe_harness_adapters(self) -> tuple[SysInitCheckResult, list[str]]:
        t0 = time.perf_counter()
        present: list[str] = []
        missing: list[str] = []
        for label, rel_path in _EXPECTED_HARNESS_ADAPTERS:
            if (self.workspace_root / rel_path).is_file():
                present.append(rel_path)
            else:
                missing.append(f"{label} ({rel_path})")

        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        if not missing:
            return (
                SysInitCheckResult(
                    probe_id="harness_adapters",
                    name="Multi-Harness /sysinit Adapters",
                    status=SysInitProbeStatus.PASS,
                    duration_ms=duration_ms,
                    detail=f"All {len(present)}/{len(_EXPECTED_HARNESS_ADAPTERS)} adapters present",
                    evidence={"present": present},
                ),
                present,
            )

        return (
            SysInitCheckResult(
                probe_id="harness_adapters",
                name="Multi-Harness /sysinit Adapters",
                status=SysInitProbeStatus.WARN,
                duration_ms=duration_ms,
                detail=f"Missing {len(missing)} adapter(s): {', '.join(missing[:3])}",
                evidence={"present": present, "missing": missing},
                remediation_action="Restore missing multi-harness /sysinit entrypoints",
            ),
            present,
        )

    def run(
        self,
        *,
        fix: bool = True,
        use_cache: bool = True,
        skip_mcp_probe: bool = False,
    ) -> SysInitReport:
        """Execute all wake-up probes concurrently where safe and synthesize SysInitReport."""
        t0 = time.perf_counter()
        with _SYSINIT_TRACER.span(
            "sysinit.wakeup",
            attributes={"workspace": str(self.workspace_root), "fix": fix},
        ):
            expected_tools = self._expected_mcp_tools()

            def _run_with_ctx(fn: Any, *args: Any, **kwargs: Any) -> Any:
                ctx = contextvars.copy_context()
                return ctx.run(fn, *args, **kwargs)

            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                fut_git = pool.submit(_run_with_ctx, self._probe_state_and_git)
                fut_mcp = pool.submit(
                    _run_with_ctx,
                    self._probe_mcp_handshake,
                    skip_mcp_probe=skip_mcp_probe,
                    expected_tools=expected_tools,
                )
                fut_gate = pool.submit(_run_with_ctx, self._probe_fast_quality_gate)
                fut_adapters = pool.submit(_run_with_ctx, self._probe_harness_adapters)

                doc_check, doc_report = self._probe_doctor(fix=fix, use_cache=use_cache)
                onnx_check, onnx_engine, onnx_fallback = self._probe_onnx_nli()

                git_check, git_meta = fut_git.result()
                mcp_check, mcp_ok, mcp_tools = fut_mcp.result()
                gate_check = fut_gate.result()
                adapters_check, adapters_present = fut_adapters.result()

        checks = [
            git_check,
            doc_check,
            onnx_check,
            mcp_check,
            gate_check,
            adapters_check,
        ]
        pending_actions = [
            f"[{c.probe_id}] {c.remediation_action}"
            for c in checks
            if c.status in (SysInitProbeStatus.WARN, SysInitProbeStatus.FAIL)
            and c.remediation_action
        ]

        has_fail = any(c.status == SysInitProbeStatus.FAIL for c in checks)
        has_warn = any(c.status == SysInitProbeStatus.WARN for c in checks)
        if has_fail or has_warn:
            overall = "DEGRADED"
        elif doc_report.auto_fixed_count > 0:
            overall = "REMEDIATED"
        else:
            overall = "READY"

        duration_ms = round((time.perf_counter() - t0) * 1000, 2)
        return SysInitReport(
            workspace_root=str(self.workspace_root),
            overall_status=overall,
            active_branch=str(git_meta["active_branch"]),
            state_branch=str(git_meta["state_branch"]),
            state_md_synced=bool(git_meta["state_md_synced"]),
            git_dirty_count=int(git_meta["git_dirty_count"]),
            ahead_behind=str(git_meta["ahead_behind"]),
            doctor_report=doc_report,
            onnx_probe_engine=onnx_engine,
            onnx_probe_fallback=onnx_fallback,
            mcp_handshake_ok=mcp_ok,
            mcp_tools_count=len(mcp_tools),
            expected_mcp_tools_count=len(expected_tools),
            mcp_tool_names=mcp_tools,
            harness_adapters_present=adapters_present,
            checks=checks,
            auto_fixed_count=doc_report.auto_fixed_count,
            pending_actions=pending_actions,
            duration_ms=duration_ms,
        )

    @staticmethod
    def format_compact_tag(report: SysInitReport) -> str:
        """Return a concise single-token status tag summarizing wake-up health."""
        return (
            f"SYSINIT:{report.overall_status}"
            f"(mcp={report.mcp_tools_count}/{report.expected_mcp_tools_count},"
            f"s1={report.onnx_probe_engine or 'none'})"
        )

    @staticmethod
    def format_text(report: SysInitReport) -> str:
        """Render a structured console summary of the wake-up report."""
        mcp_status = "OK" if report.mcp_handshake_ok else "FAIL/SKIPPED"
        lines = [
            "",
            "=" * 64,
            f"🚀 CORP-PIPELINE /SYSINIT ({report.overall_status}) — IMP-0057",
            "=" * 64,
            f"📁 Workspace  : {report.workspace_root}",
            f"🌿 Branch     : {report.active_branch} (state.md: {report.state_branch or 'unset'})",
            f"🧠 System-One : {report.onnx_probe_engine}"
            + (f" [fallback: {report.onnx_probe_fallback}]" if report.onnx_probe_fallback else ""),
            (
                f"🔌 MCP Stdio  : {mcp_status} "
                f"({report.mcp_tools_count}/{report.expected_mcp_tools_count} tools)"
            ),
            f"⏱️  Duration   : {report.duration_ms:.2f} ms",
            "-" * 64,
        ]
        for check in report.checks:
            lines.append(f"   • [{check.status.value}] {check.name}: {check.detail}")
        if report.pending_actions:
            lines.append("⚠️ Pending actions:")
            for item in report.pending_actions:
                lines.append(f"   - {item}")
        lines.append("=" * 64)
        return "\n".join(lines)

    @staticmethod
    def format_markdown(report: SysInitReport) -> str:
        """Render a structured Markdown wake-up report for chat harnesses."""
        lines = [
            f"# Corp-Pipeline `/sysinit` Wake-Up Report (`{report.overall_status}`)",
            f"- **Workspace**: `{report.workspace_root}`",
            f"- **Branch**: `{report.active_branch}` | **state.md**: `{report.state_branch or 'unset'}` (`synced={report.state_md_synced}`)",
            f"- **System-One**: `{report.onnx_probe_engine}`"
            + (
                f" *(fallback: {report.onnx_probe_fallback})*" if report.onnx_probe_fallback else ""
            ),
            f"- **MCP Stdio**: `{'OK' if report.mcp_handshake_ok else 'FAIL/SKIPPED'}` (`{report.mcp_tools_count}/{report.expected_mcp_tools_count}` tools)",
            f"- **Duration**: `{report.duration_ms:.2f} ms`",
            "",
            "| Probe | Status | Duration (ms) | Detail |",
            "|---|---|---:|---|",
        ]
        for check in report.checks:
            lines.append(
                f"| `{check.probe_id}` | `{check.status.value}` | {check.duration_ms:.2f} | {check.detail} |"
            )
        if report.pending_actions:
            lines.extend(["", "## Pending Actions"])
            lines.extend(f"- {item}" for item in report.pending_actions)
        return "\n".join(lines)
