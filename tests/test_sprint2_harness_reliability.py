"""tests/test_sprint2_harness_reliability.py - Shift-Left TDD Suite for Sprint 2.

Covers:
- IMP-0086: `audit --strict` text output prints the pytest failure lines.
- IMP-0087: the generated pre-push hook reads CORP_PREPUSH_WORKERS (default auto).
- IMP-0100: launch_mcp.mjs resolves the interpreter via CORP_PYTHON_BIN when
  the PATH has no python (parity with the doctor's known locations).
- IMP-0101: fail-closed guard errors carry the exact remediation command.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from corporate_engineer.quality.gate import QualityGateRunner

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_DIR = WORKSPACE_ROOT / ".agents" / "plugins" / "corporate-engineer"
GUARD_PATH = WORKSPACE_ROOT / ".agents" / "orchestration" / "hooks" / "pre_tool_security_guard.py"


def _load_module(name: str, file_path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, file_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# =============================================================================
# IMP-0086: audit text output shows the pytest failure lines
# =============================================================================


def test_audit_text_output_shows_failed_test(monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    """IMP-0086: a failing strict audit must print the failing nodeid, not only FAIL."""
    from corporate_engineer.cli.commands.quality import handle_audit

    failing_stdout = (
        "tests/test_demo.py::test_red\n"
        "FAILED tests/test_demo.py::test_red - assert 1 == 2\n"
        "1 failed in 0.10s\n"
    )

    def _fake_run_tests(self, timeout=0.0, marker=None):
        return {
            "passed": False,
            "command": "pytest",
            "exit_code": 1,
            "stdout": failing_stdout,
            "stderr": "",
        }

    def _fake_secret_scan(self):
        return {"passed": True, "findings": []}

    def _fake_wiring_audit(self, strict_reachability=False):
        return {
            "passed": True,
            "unwired_modules": [],
            "missing_test_modules": [],
            "report": {},
            "runtime_reachability": {},
        }

    monkeypatch.setattr(QualityGateRunner, "run_tests", _fake_run_tests)
    monkeypatch.setattr(QualityGateRunner, "run_secret_scan", _fake_secret_scan)
    monkeypatch.setattr(QualityGateRunner, "run_wiring_audit", _fake_wiring_audit)

    args = argparse.Namespace(
        path=".", strict=True, wiring=False, mutation=False, format="text", test_marker=None
    )
    assert handle_audit(args) == 1

    out = capsys.readouterr().out
    assert "Strict Test Verification FAIL" in out
    assert "FAILED tests/test_demo.py::test_red" in out


# =============================================================================
# IMP-0087: pre-push workers configurable per environment
# =============================================================================


def test_pre_push_hook_workers_env_overridable(tmp_path: Path) -> None:
    """IMP-0087: the generated pre-push hook reads CORP_PREPUSH_WORKERS (default auto)."""
    from corporate_engineer.quality.git_hooks_installer import install_git_hooks

    (tmp_path / ".git" / "hooks").mkdir(parents=True, exist_ok=True)
    assert install_git_hooks(tmp_path) is True

    hook = (tmp_path / ".git" / "hooks" / "pre-push").read_text(encoding="utf-8")
    assert '--workers "${CORP_PREPUSH_WORKERS:-auto}"' in hook


# =============================================================================
# IMP-0100: launcher resolves python without relying on PATH
# =============================================================================


def test_launcher_resolves_python_via_env_override(tmp_path: Path) -> None:
    """IMP-0100: with no python on PATH, CORP_PYTHON_BIN is used instead of ENOENT."""
    wrapper_mjs = PLUGIN_DIR / "launch_mcp.mjs"
    assert wrapper_mjs.is_file(), f"Missing Node MCP wrapper: {wrapper_mjs}"
    node_bin = shutil.which("node")
    assert node_bin is not None, "node must be installed to run launch_mcp.mjs"

    fake_plugin = tmp_path / ".agents" / "plugins" / "corporate-engineer"
    fake_plugin.mkdir(parents=True)
    shutil.copy2(wrapper_mjs, fake_plugin / "launch_mcp.mjs")
    (fake_plugin / "launch_mcp.py").write_text(
        'import sys; print(\'{"jsonrpc":"2.0","id":1,"result":{"ok":true}}\')\n',
        encoding="utf-8",
    )

    env = {**os.environ, "PATH": "", "CORP_PYTHON_BIN": sys.executable}
    proc = subprocess.run(
        [node_bin, str(fake_plugin / "launch_mcp.mjs")],
        cwd=str(fake_plugin),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout.strip())["result"]["ok"] is True
    fallback = json.loads(proc.stderr.strip().splitlines()[0])
    assert fallback["fallback"] == sys.executable


# =============================================================================
# IMP-0101: guard remediation hint on fail-closed internal errors
# =============================================================================


def test_guard_internal_error_includes_remediation(monkeypatch: pytest.MonkeyPatch) -> None:
    """IMP-0101: a fail-closed internal error must carry the exact remediation command."""
    monkeypatch.delenv("CORP_HOOK_FAIL_OPEN", raising=False)
    guard = _load_module("pre_tool_security_guard_under_test", GUARD_PATH)

    reason = guard._internal_error_reason(RuntimeError("No module named 'corporate_engineer'"))
    assert "No module named 'corporate_engineer'" in reason
    assert "uv python install 3.11.9" in reason
    assert "uv pip install" in reason

    decision = guard._fallback_decision(reason)
    assert decision["decision"] == "deny"
    assert "uv python install 3.11.9" in decision["reason"]
