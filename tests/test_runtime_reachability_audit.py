"""
Shift-Left TDD for IMP-0052 / ADR-044: Runtime Reachability Audit (zero shelf code).

Covers:
- bucket classification (LIVE_HOOK / LIVE_MCP / OFFLINE_TOOL / CLI_ONLY / ORPHAN)
- prohibition of ``__init__.py`` re-export as a bridge
- stale allowlist detection (allowlist cannot rot silently)
- real repository invariant: zero CLI-only domain modules, zero orphans
- strict enforcement through QualityGateRunner.run_wiring_audit(strict_reachability=True)
"""

from __future__ import annotations

import json
from pathlib import Path

from corporate_engineer.quality.gate import QualityGateRunner
from corporate_engineer.quality.wiring_auditor import RuntimeReachabilityAudit

REPO_ROOT = Path(__file__).resolve().parents[1]


def _write(path: Path, source: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def _build_workspace(root: Path, *, bridge: bool = False) -> None:
    pkg = root / "src" / "corporate_engineer"
    _write(pkg / "__init__.py", "")
    _write(pkg / "models.py", "class Model:\n    pass\n")
    _write(pkg / "live_hook_mod.py", "from corporate_engineer.models import Model\n")
    _write(pkg / "live_mcp_mod.py", "VALUE = 1\n")
    _write(pkg / "offline_mod.py", "VALUE = 2\n")
    _write(pkg / "cli_only_mod.py", "VALUE = 3\n")
    _write(pkg / "orphan_mod.py", "VALUE = 4\n")

    _write(pkg / "mcp" / "__init__.py", "")
    _write(pkg / "mcp" / "server.py", "from corporate_engineer.live_mcp_mod import VALUE\n")

    _write(pkg / "cli" / "__init__.py", "")
    _write(pkg / "cli" / "main.py", "from corporate_engineer.cli_only_mod import VALUE\n")

    _write(
        root / ".agents" / "hooks.json",
        json.dumps(
            {
                "corp-pipeline-orchestrator": {
                    "enabled": True,
                    "SessionStart": [
                        {
                            "type": "command",
                            "command": "python orchestration/hooks/run_hook.py session_start",
                        }
                    ],
                }
            }
        ),
    )
    _write(
        root / ".agents" / "orchestration" / "hooks" / "session_start.py",
        "from corporate_engineer.live_hook_mod import Model\n",
    )

    if bridge:
        _write(pkg / "bridge_mod.py", "VALUE = 5\n")
        _write(pkg / "__init__.py", "from corporate_engineer import bridge_mod  # noqa: F401\n")
        _write(
            root / ".agents" / "orchestration" / "hooks" / "session_start.py",
            "import corporate_engineer\n",
        )


def test_reachability_classifies_every_bucket(tmp_path: Path) -> None:
    """Audit must separate live, offline, CLI-only and orphan modules deterministically."""
    _build_workspace(tmp_path)

    report = RuntimeReachabilityAudit(
        workspace_root=tmp_path,
        offline_allowlist=("corporate_engineer.offline_mod",),
        cli_only_allowlist=(),
    ).run()

    assert "corporate_engineer.live_hook_mod" in report.live_hook_modules
    assert "corporate_engineer.models" in report.live_hook_modules
    assert "corporate_engineer.live_mcp_mod" in report.live_mcp_modules
    assert report.offline_tool_modules == ["corporate_engineer.offline_mod"]
    assert report.cli_only_modules == ["corporate_engineer.cli_only_mod"]
    assert report.orphan_modules == ["corporate_engineer.orphan_mod"]
    assert report.stale_allowlist_modules == []
    assert report.passed is False
    assert any("orphan_mod" in action for action in report.remediation_actions)


def test_init_reexport_is_never_a_bridge(tmp_path: Path) -> None:
    """A module reachable only through ``__init__.py`` re-export is not live code."""
    _build_workspace(tmp_path, bridge=True)

    report = RuntimeReachabilityAudit(workspace_root=tmp_path).run()

    every_live = set(report.live_hook_modules) | set(report.live_mcp_modules)
    assert "corporate_engineer.bridge_mod" not in every_live
    assert "corporate_engineer.bridge_mod" in report.orphan_modules


def test_stale_allowlist_entry_is_reported(tmp_path: Path) -> None:
    """Allowlist entries pointing at missing modules must fail the audit (no silent rot)."""
    _build_workspace(tmp_path)

    report = RuntimeReachabilityAudit(
        workspace_root=tmp_path,
        offline_allowlist=("corporate_engineer.ghost_mod",),
        cli_only_allowlist=(),
    ).run()

    assert report.stale_allowlist_modules == ["corporate_engineer.ghost_mod"]
    assert report.passed is False
    assert any("ghost_mod" in action for action in report.remediation_actions)


def test_real_repository_has_no_shelf_code() -> None:
    """The shipped repository must keep every domain module live or explicitly offline."""
    report = RuntimeReachabilityAudit(workspace_root=REPO_ROOT).run()

    from corporate_engineer.quality.wiring_auditor import DEFAULT_CLI_ONLY_ALLOWLIST
    declared = set(DEFAULT_CLI_ONLY_ALLOWLIST)
    assert set(report.cli_only_modules).issubset(declared)
    assert report.orphan_modules == []
    assert report.stale_allowlist_modules == []
    assert report.passed is True
    assert "corporate_engineer.mcp.hub" in report.live_mcp_modules
    assert "corporate_engineer.system_one.dataset" in report.live_mcp_modules
    assert "corporate_engineer.quality.gate" in report.live_hook_modules


def test_quality_gate_strict_reachability_rejects_unreachable_module(tmp_path: Path) -> None:
    """Strict wiring gate must fail when a domain module has no declared destination."""
    _build_workspace(tmp_path)

    result = QualityGateRunner(project_root=tmp_path).run_wiring_audit(strict_reachability=True)

    assert result["runtime_reachability"]["passed"] is False
    assert result["runtime_reachability"]["orphan_modules"] == [
        "corporate_engineer.offline_mod",
        "corporate_engineer.orphan_mod",
    ]
    assert result["passed"] is False


def test_opencode_plugin_is_a_reachability_root(tmp_path: Path) -> None:
    """IMP-0055: a hook dispatched only by the OpenCode plugin is still live code."""
    _build_workspace(tmp_path)
    pkg = tmp_path / "src" / "corporate_engineer"
    _write(pkg / "plugin_hook_mod.py", "VALUE = 6\n")
    _write(
        tmp_path / ".agents" / "orchestration" / "hooks" / "plugin_only_hook.py",
        "from corporate_engineer.plugin_hook_mod import VALUE\n",
    )
    # hooks.json does NOT dispatch plugin_only_hook; only the harness plugin does.
    _write(
        tmp_path / ".opencode" / "plugins" / "corp-pipeline" / "index.js",
        'dispatch(root, "plugin_only_hook", {});\n',
    )

    report = RuntimeReachabilityAudit(
        workspace_root=tmp_path,
        offline_allowlist=("corporate_engineer.offline_mod",),
        cli_only_allowlist=(),
    ).run()

    assert "corporate_engineer.plugin_hook_mod" in report.live_hook_modules


def test_hook_without_any_dispatch_root_remains_orphan(tmp_path: Path) -> None:
    """IMP-0055: a hook script imported by nobody dispatched stays orphan (no false live)."""
    _build_workspace(tmp_path)
    pkg = tmp_path / "src" / "corporate_engineer"
    _write(pkg / "undispatched_mod.py", "VALUE = 7\n")
    _write(
        tmp_path / ".agents" / "orchestration" / "hooks" / "undispatched_hook.py",
        "from corporate_engineer.undispatched_mod import VALUE\n",
    )
    _write(
        tmp_path / ".opencode" / "plugins" / "corp-pipeline" / "index.js",
        'dispatch(root, "session_start", {});\n',
    )

    report = RuntimeReachabilityAudit(
        workspace_root=tmp_path,
        offline_allowlist=("corporate_engineer.offline_mod",),
        cli_only_allowlist=(),
    ).run()

    assert "corporate_engineer.undispatched_mod" in report.orphan_modules


def test_quality_gate_strict_reachability_accepts_wired_repository() -> None:
    """The real repository must satisfy the strict reachability contract."""
    result = QualityGateRunner(project_root=REPO_ROOT).run_wiring_audit(strict_reachability=True)

    assert result["runtime_reachability"]["passed"] is True
    from corporate_engineer.quality.wiring_auditor import DEFAULT_CLI_ONLY_ALLOWLIST
    declared = set(DEFAULT_CLI_ONLY_ALLOWLIST)
    assert set(result["runtime_reachability"]["cli_only_modules"]).issubset(declared)
    assert result["passed"] is True
