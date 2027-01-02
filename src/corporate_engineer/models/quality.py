"""Quality DTOs of corporate-engineer, re-exported by ``corporate_engineer.models``.

Split by domain for IMP-0072 / ADR-061; the package ``__init__`` preserves the full
historical import surface.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import Field, computed_field

from corporate_engineer.models.base import _FrozenDTO

try:
    from datetime import UTC, datetime
except ImportError:
    from datetime import datetime, timezone

    UTC = timezone.utc  # noqa: UP017 # type: ignore[assignment]


class Mutant(_FrozenDTO):
    id: str
    file_path: str
    line_number: int
    original_op: str
    mutated_op: str
    status: str = "SURVIVED"  # KILLED | SURVIVED | ERROR
    killed_by_test: str | None = None
    error_message: str | None = None


class MutationReport(_FrozenDTO):
    total_mutants: int
    killed: int
    survived: int
    errors: int
    mutation_score: float
    mutants: list[Mutant] = Field(default_factory=list)
    skipped_equivalent: int = Field(
        default=0, description="IMP-0051: mutation points skipped as semantically equivalent"
    )


class SurgicalTestReport(_FrozenDTO):
    base_branch: str = "main"
    changed_files: list[str] = Field(default_factory=list)
    affected_tests: list[str] = Field(default_factory=list)
    command: str = ""
    executed: bool = False
    exit_code: int = 0
    stdout: str = ""
    stderr: str = ""
    duration_ms: float = 0.0
    passed: bool = True


class StorageTarget(_FrozenDTO):
    category: str  # "cache", "model", "audio_cache", "temp"
    name: str  # "gpt4all_model", "ollama_model", "spotify_cache", "pip_cache"
    path: str
    size_bytes: int = 0
    is_safe: bool = True
    description: str = ""


class StorageCleanResult(_FrozenDTO):
    target_name: str
    path: str
    freed_bytes: int = 0
    success: bool
    error: str | None = None


class StorageOptimizationReport(_FrozenDTO):
    total_freed_bytes: int = 0
    total_freed_gb: float = 0.0
    results: list[StorageCleanResult] = Field(default_factory=list)
    dry_run: bool = False


class ContractSeverity(str, Enum):
    """Severity of a governance contract violation (IMP-0065 / ADR-058)."""

    BLOCK = "BLOCK"
    WARN = "WARN"


class ContractViolation(_FrozenDTO):
    contract_id: str
    severity: ContractSeverity
    detail: str
    remediation: str = ""


class ContractAuditReport(_FrozenDTO):
    workspace_root: str
    passed: bool
    violations: list[ContractViolation] = Field(default_factory=list)
    checked_contracts: list[str] = Field(default_factory=list)
    duration_ms: float = 0.0
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class ModuleWiringStatus(_FrozenDTO):
    module_path: str = Field(description="Relative path of the module")
    is_exported: bool = Field(default=False, description="Whether primary symbols are exported")
    has_test_coverage: bool = Field(default=False, description="Whether matching test exists")
    is_cli_registered: bool = Field(default=False, description="Whether exposed in CLI")
    is_domain_mapped: bool = Field(default=False, description="Whether mapped in prompt refiner")
    exported_symbols: list[str] = Field(default_factory=list, description="Public exported symbols")


class WiringAuditReport(_FrozenDTO):
    total_modules: int = Field(default=0, description="Total source modules audited")
    connected_modules: list[str] = Field(default_factory=list, description="Fully wired modules")
    unwired_modules: list[str] = Field(
        default_factory=list, description="Unwired or orphan modules"
    )
    missing_test_modules: list[str] = Field(
        default_factory=list, description="Modules without tests"
    )
    orphan_symbols: list[str] = Field(
        default_factory=list, description="Unused/orphan public symbols"
    )
    passed: bool = Field(default=True, description="Whether wiring audit cleared quality gate")
    remediation_actions: list[str] = Field(
        default_factory=list, description="Actionable remediation steps"
    )
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class RuntimeReachabilityReport(_FrozenDTO):
    """IMP-0052 / ADR-044: proof that every domain module is reachable from the live loop."""

    total_modules: int = Field(default=0, description="Total leaf domain modules audited")
    live_hook_modules: list[str] = Field(
        default_factory=list, description="Modules reachable from dispatched lifecycle hooks"
    )
    live_mcp_modules: list[str] = Field(
        default_factory=list, description="Modules reachable from active MCP tool handlers"
    )
    offline_tool_modules: list[str] = Field(
        default_factory=list, description="Allowlisted modules executed manually/offline"
    )
    cli_only_modules: list[str] = Field(
        default_factory=list, description="Modules reachable only through the CLI surface"
    )
    orphan_modules: list[str] = Field(
        default_factory=list, description="Modules unreachable from any entry point"
    )
    stale_allowlist_modules: list[str] = Field(
        default_factory=list, description="Allowlist entries pointing at missing modules"
    )
    passed: bool = Field(default=True, description="Whether zero shelf code was detected")
    remediation_actions: list[str] = Field(
        default_factory=list, description="Actionable remediation steps"
    )
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class RemediationScope(str, Enum):
    """Safety boundary governing whether EnvironmentDoctor can auto-remediate."""

    SAFE_LOCAL = "SAFE_LOCAL"
    SYSTEM_MUTATION = "SYSTEM_MUTATION"


class DoctorCheckStatus(str, Enum):
    """Outcome status of an EnvironmentDoctor probe/remediation check."""

    PASS = "PASS"
    FIXED = "FIXED"
    WARN = "WARN"
    FAIL = "FAIL"


class DoctorCheckResult(_FrozenDTO):
    """Result of a single closed-loop Probe -> Remediate -> Re-Verify check."""

    check_id: str
    name: str
    status: DoctorCheckStatus
    scope: RemediationScope = RemediationScope.SAFE_LOCAL
    auto_remediated: bool = False
    detail: str = ""
    remediation_action: str = ""


class EnvironmentDoctorReport(_FrozenDTO):
    """Consolidated report produced by EnvironmentDoctor (IMP-0048 / ADR-041)."""

    workspace_root: str
    overall_status: str = "HEALTHY"  # HEALTHY | REMEDIATED | DEGRADED
    checks: list[DoctorCheckResult] = Field(default_factory=list)
    auto_fixed_count: int = 0
    pending_safe_fixes: list[str] = Field(default_factory=list)
    pending_system_mutations: list[str] = Field(default_factory=list)
    duration_ms: float = 0.0
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class PhaseContractStatus(str, Enum):
    """Outcome of auditing the recorded phase/engine order against the contract."""

    PASS = "PASS"
    VIOLATION = "VIOLATION"


class PhaseEvent(_FrozenDTO):
    """Single recorded engine execution inside a pipeline phase (IMP-0064)."""

    phase: str = Field(description="Pipeline phase, e.g. PHASE_0, GATE_1, GATE_2")
    engine: str = Field(description="Engine or step executed inside the phase")
    sequence: int = Field(ge=1, description="Monotonic position within the captured stream")


class PhaseOrderRule(_FrozenDTO):
    """Declarative ordering/precondition rule for one phase (IMP-0064)."""

    rule_id: str = Field(description="Stable rule identifier, e.g. P0-REF-CTX")
    phase: str = Field(description="Phase the rule applies to")
    before: str = Field(description="Engine that must execute first / be present")
    after: str = Field(description="Engine whose presence requires `before`")
    description: str = Field(default="", description="Human-readable rationale")
    skip_marker: str | None = Field(
        default=None,
        description="Optional explicit event proving `before` was intentionally skipped",
    )


class PhaseContractViolation(_FrozenDTO):
    """One violated phase-order rule with observed evidence (IMP-0064)."""

    rule_id: str
    phase: str
    expected: str
    observed: str
    detail: str = ""


class PhaseContractReport(_FrozenDTO):
    """Consolidated result of a phase contract audit (IMP-0064)."""

    passed: bool
    status: PhaseContractStatus
    violations: list[PhaseContractViolation] = Field(default_factory=list)
    events_count: int = Field(default=0, description="Recorded events audited")
    rules_checked: int = Field(default=0, description="Contract rules evaluated")
    contract_version: str = Field(default="1.0")
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class StructuralBudgetSeverity(str, Enum):
    """Severity of a structural budget finding (IMP-0069 / ADR-061)."""

    WARN = "WARN"
    FAIL = "FAIL"


class StructuralBudgetViolation(_FrozenDTO):
    """One measured structural budget violation (IMP-0069 / ADR-061)."""

    rule: str = Field(
        description="file_loc | function_loc | class_methods | baseline_growth | baseline_stale"
    )
    path: str = Field(description="Workspace-relative POSIX path of the measured file")
    symbol: str = Field(default="", description="Function/method/class qualname when applicable")
    measured: int = Field(ge=0, description="Measured value (LOC or method count)")
    limit: int = Field(ge=0, description="Limit or frozen baseline value that was exceeded")
    severity: StructuralBudgetSeverity


class StructuralBudgetReport(_FrozenDTO):
    """Consolidated structural budget audit with ratchet baseline (IMP-0069)."""

    violations: tuple[StructuralBudgetViolation, ...] = ()
    baseline_size: int = Field(default=0, description="Frozen baseline entries loaded")
    files_scanned: int = Field(default=0, description="Python files measured")
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())

    @computed_field  # type: ignore[prop-decorator]
    @property
    def passed(self) -> bool:
        """Return True when no FAIL-level violation is present (WARN never blocks)."""
        return not any(
            violation.severity is StructuralBudgetSeverity.FAIL for violation in self.violations
        )


class RealityClassification(str, Enum):
    """Evidence-based classification of a harness capability (IMP-0058)."""

    REAL_ENFORCED = "REAL_ENFORCED"
    DETERMINISTIC_PROXY = "DETERMINISTIC_PROXY"
    COSMETIC_OR_NOOP = "COSMETIC_OR_NOOP"


class RealityProbeStatus(str, Enum):
    """Outcome of a single anti-theater probe."""

    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


class RealityCheckResult(_FrozenDTO):
    """One capability probe result with harness, classification and evidence."""

    probe_id: str
    harness: str
    capability: str
    status: RealityProbeStatus
    classification: RealityClassification
    duration_ms: float = 0.0
    detail: str = ""
    evidence: dict[str, Any] = Field(default_factory=dict)


class RealityAuditReport(_FrozenDTO):
    """Aggregated anti-theater audit across harnesses and capabilities."""

    workspace_root: str
    passed: bool
    checks: list[RealityCheckResult] = Field(default_factory=list)
    classification_counts: dict[str, int] = Field(default_factory=dict)
    cosmetic_capabilities: list[str] = Field(default_factory=list)
    duration_ms: float = 0.0
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class SpecScaffoldRequirement(_FrozenDTO):
    """One requirement extracted from a spec and its scaffold status."""

    req_id: str
    has_test_citation: bool
    citing_tests: tuple[str, ...] = ()
    task_covered: bool = False


class SpecScaffoldEloStatus(_FrozenDTO):
    """Presence status for one of the 6 mandatory wiring elos."""

    elo: str
    present: bool
    evidence: str = ""


class SpecScaffoldReport(_FrozenDTO):
    """Deterministic scaffold report generated from an SDD spec (IMP-0130)."""

    spec_dir: str
    imp_id: str = ""
    requirements: tuple[SpecScaffoldRequirement, ...] = ()
    elo_checklist: tuple[SpecScaffoldEloStatus, ...] = ()
    warnings: tuple[str, ...] = ()
    suggested_test_stub: str = ""
    stub_path: str = ""

    @computed_field  # type: ignore[prop-decorator]
    @property
    def passed(self) -> bool:
        """True when every requirement is cited and all reported elos are present."""
        return all(r.has_test_citation for r in self.requirements) and all(
            e.present for e in self.elo_checklist
        )
