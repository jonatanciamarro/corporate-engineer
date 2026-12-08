"""Anti-Theater Reality Audit Engine (IMP-0058 / ADR-051).

Proves effect, not reachability: every probe exercises a real contract and
classifies the capability as REAL_ENFORCED, DETERMINISTIC_PROXY or
COSMETIC_OR_NOOP. Read-only: no host or workspace mutation.
"""

from __future__ import annotations

import importlib.util
import json
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any

from corporate_engineer.models import (
    RealityAuditReport,
    RealityCheckResult,
    RealityClassification,
    RealityProbeStatus,
)
from corporate_engineer.quality.tool_security_guard import evaluate_tool_security
from corporate_engineer.quality.wiring_auditor import CapabilityWiringAuditor

_LIFECYCLE_HOOKS: tuple[str, ...] = (
    "session_start",
    "proactive_advisor",
    "pre_tool_security_guard",
    "post_tool_auto_healer",
    "session_turnover_gate",
)

_HARNESS_CONFIGS: dict[str, tuple[str, tuple[str, ...]]] = {
    "antigravity": (".agents/hooks.json", _LIFECYCLE_HOOKS),
    "opencode": (".opencode/plugins/corp-pipeline/index.js", _LIFECYCLE_HOOKS),
    "claude-code": (".claude/settings.json", _LIFECYCLE_HOOKS),
    "codex": (".codex/hooks.json", _LIFECYCLE_HOOKS),
}

# Built at runtime so this source file never contains a credential-shaped literal.
_SYNTHETIC_SECRET = "AKIA" + "IOSFODNN7EXAMPLE"

_ProbeResult = tuple[RealityProbeStatus, RealityClassification, str, dict[str, Any]]


class RealityAuditEngine:
    """Classify harness capabilities by exercising their real contracts."""

    def __init__(self, workspace_root: str | Path = ".") -> None:
        self.workspace_root = Path(workspace_root).resolve()

    # -- probes -----------------------------------------------------------

    def _probe_secret_guard(self) -> _ProbeResult:
        cases: dict[str, dict[str, Any]] = {
            "write_file": {
                "toolCall": {
                    "name": "write_file",
                    "args": {"Path": "x.py", "Content": f"AWS = '{_SYNTHETIC_SECRET}'"},
                }
            },
            "edit_file": {
                "toolCall": {
                    "name": "edit_file",
                    "args": {"Path": "x.py", "Replacement": f"AWS = '{_SYNTHETIC_SECRET}'"},
                }
            },
            "multiedit": {
                "toolCall": {
                    "name": "edit_file",
                    "args": {"Path": "x.py", "Content": f"AWS = '{_SYNTHETIC_SECRET}'"},
                }
            },
            "bash": {
                "toolCall": {
                    "name": "bash",
                    "args": {"CommandLine": f"export AWS={_SYNTHETIC_SECRET}"},
                }
            },
        }
        blocked = [
            name
            for name, payload in cases.items()
            if evaluate_tool_security(payload).get("decision") in {"deny", "block"}
        ]
        evidence = {"cases": sorted(cases), "blocked": blocked}
        if len(blocked) == len(cases):
            return (
                RealityProbeStatus.PASS,
                RealityClassification.REAL_ENFORCED,
                f"All {len(cases)} secret payload shapes blocked",
                evidence,
            )
        return (
            RealityProbeStatus.FAIL,
            RealityClassification.COSMETIC_OR_NOOP,
            f"Only {len(blocked)}/{len(cases)} secret payload shapes blocked",
            evidence,
        )

    def _load_stop_hook(self) -> Any:
        path = (
            self.workspace_root / ".agents" / "orchestration" / "hooks" / "session_turnover_gate.py"
        )
        spec = importlib.util.spec_from_file_location("corp_stop_hook_probe", path)
        if spec is None or spec.loader is None:
            raise FileNotFoundError(f"Stop hook not loadable: {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def _probe_stop_hook(self) -> _ProbeResult:
        hook = self._load_stop_hook()
        verdict = hook.build_turnover_verdict(
            quality_failures=["secret_scan reprovado"],
            dirty_count=0,
            state_branch="main",
            active_branch="main",
            unpushed_count=0,
            stop_hook_active=False,
        )
        blocked = verdict.get("decision") == "block"
        evidence = {"verdict": verdict}
        return (
            RealityProbeStatus.PASS if blocked else RealityProbeStatus.FAIL,
            RealityClassification.REAL_ENFORCED
            if blocked
            else RealityClassification.COSMETIC_OR_NOOP,
            "Stop hook blocks on quality failure"
            if blocked
            else "Stop hook is consultative only (no block)",
            evidence,
        )

    def _probe_harness(self, harness: str, config_rel: str, hooks: tuple[str, ...]) -> _ProbeResult:
        config_path = self.workspace_root / config_rel
        if not config_path.is_file():
            return (
                RealityProbeStatus.FAIL,
                RealityClassification.COSMETIC_OR_NOOP,
                f"Harness config missing: {config_rel}",
                {"config": config_rel, "missing": list(hooks)},
            )
        source = config_path.read_text(encoding="utf-8", errors="ignore")
        missing = [hook for hook in hooks if hook not in source]
        if missing:
            return (
                RealityProbeStatus.WARN,
                RealityClassification.DETERMINISTIC_PROXY,
                f"{config_rel} dispatches {len(hooks) - len(missing)}/{len(hooks)} hooks",
                {"config": config_rel, "missing": missing},
            )
        return (
            RealityProbeStatus.PASS,
            RealityClassification.REAL_ENFORCED,
            f"{config_rel} dispatches all {len(hooks)} lifecycle hooks",
            {"config": config_rel, "hooks": list(hooks)},
        )

    def _probe_wiring(self) -> _ProbeResult:
        report = CapabilityWiringAuditor(workspace_root=self.workspace_root).audit()
        evidence = {
            "total_modules": report.total_modules,
            "missing_test_modules": report.missing_test_modules,
            "orphan_symbols": report.orphan_symbols[:10],
        }
        if not report.passed:
            return (
                RealityProbeStatus.FAIL,
                RealityClassification.COSMETIC_OR_NOOP,
                "Capability wiring audit failed",
                evidence,
            )
        return (
            RealityProbeStatus.PASS,
            RealityClassification.DETERMINISTIC_PROXY,
            (
                f"Static wiring passed ({report.total_modules} modules, "
                f"{len(report.orphan_symbols)} orphan symbol(s) reported)"
            ),
            evidence,
        )

    # -- aggregation ------------------------------------------------------

    def _make_check(
        self,
        probe_id: str,
        harness: str,
        capability: str,
        probe: Callable[[], _ProbeResult],
    ) -> RealityCheckResult:
        started = time.perf_counter()
        try:
            status, classification, detail, evidence = probe()
        except Exception as exc:  # noqa: BLE001
            status = RealityProbeStatus.FAIL
            classification = RealityClassification.COSMETIC_OR_NOOP
            detail = f"{type(exc).__name__}: {exc}"
            evidence = {}
        return RealityCheckResult(
            probe_id=probe_id,
            harness=harness,
            capability=capability,
            status=status,
            classification=classification,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
            detail=detail,
            evidence=evidence,
        )

    def run(self) -> RealityAuditReport:
        started = time.perf_counter()
        checks: list[RealityCheckResult] = [
            self._make_check(
                "pretool_secret_guard",
                "all",
                "PreToolUse secret guard",
                self._probe_secret_guard,
            ),
            self._make_check(
                "stop_turnover_gate", "all", "Stop turnover gate", self._probe_stop_hook
            ),
        ]
        for harness, (config_rel, hooks) in _HARNESS_CONFIGS.items():
            checks.append(
                self._make_check(
                    f"harness_{harness}",
                    harness,
                    "lifecycle hooks",
                    partial(self._probe_harness, harness, config_rel, hooks),
                )
            )
        checks.append(
            self._make_check("wiring_oracle", "all", "Capability wiring", self._probe_wiring)
        )

        classification_counts: dict[str, int] = {}
        for check in checks:
            key = check.classification.value
            classification_counts[key] = classification_counts.get(key, 0) + 1

        passed = all(check.status != RealityProbeStatus.FAIL for check in checks) and not any(
            check.classification == RealityClassification.COSMETIC_OR_NOOP for check in checks
        )

        return RealityAuditReport(
            workspace_root=str(self.workspace_root),
            passed=passed,
            checks=checks,
            classification_counts=classification_counts,
            cosmetic_capabilities=[
                check.capability
                for check in checks
                if check.classification == RealityClassification.COSMETIC_OR_NOOP
            ],
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
        )


def format_reality_report(report: RealityAuditReport) -> str:
    """Render a compact human-readable anti-theater report."""
    lines = [
        f"Reality Audit: {'PASS' if report.passed else 'FAIL'} ({report.duration_ms} ms)",
        f"Classifications: {json.dumps(report.classification_counts, ensure_ascii=False)}",
    ]
    for check in report.checks:
        lines.append(
            f" - [{check.status.value}] {check.probe_id} ({check.harness}): "
            f"{check.classification.value} - {check.detail}"
        )
    if report.cosmetic_capabilities:
        lines.append(f"Cosmetic capabilities: {', '.join(report.cosmetic_capabilities)}")
    return "\n".join(lines)
