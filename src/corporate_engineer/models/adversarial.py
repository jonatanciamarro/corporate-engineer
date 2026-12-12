"""Adversarial DTOs of corporate-engineer, re-exported by ``corporate_engineer.models``.

Split by domain for IMP-0072 / ADR-061; the package ``__init__`` preserves the full
historical import surface.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import Field

from corporate_engineer.models.base import _FrozenDTO

try:
    from datetime import UTC, datetime
except ImportError:
    from datetime import datetime, timezone

    UTC = timezone.utc  # noqa: UP017 # type: ignore[assignment]


class RedTeamVulnerabilitySeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class RedTeamThreatCategory(str, Enum):
    CONCURRENCY = "CONCURRENCY"
    FAULT_TOLERANCE = "FAULT_TOLERANCE"
    PRIVILEGE_MCP = "PRIVILEGE_MCP"
    NETWORK_TIMEOUTS = "NETWORK_TIMEOUTS"
    DATA_INTEGRITY = "DATA_INTEGRITY"


class AdversarialEvidenceKind(str, Enum):
    """Provenance of the evidence backing an adversarial verdict (IMP-0060)."""

    HEURISTIC_PATTERN = "HEURISTIC_PATTERN"
    AST_STRUCTURAL = "AST_STRUCTURAL"
    SEMANTIC_JUDGE = "SEMANTIC_JUDGE"
    GIT_EVIDENCE = "GIT_EVIDENCE"
    HUMAN_EVIDENCE = "HUMAN_EVIDENCE"


class EvidenceRecordKind(str, Enum):
    """Origin of one piece of adversarial evidence (IMP-0066 / ADR-059)."""

    HEURISTIC = "HEURISTIC"
    AST = "AST"
    TEST_RESULT = "TEST_RESULT"
    GIT = "GIT"
    HUMAN = "HUMAN"


class EvidenceRecord(_FrozenDTO):
    kind: EvidenceRecordKind
    source: str
    detail: str
    digest: str = ""


class ProbeOutcome(str, Enum):
    """Executable probe result: RED reproduces the flaw, GREEN proves the control."""

    RED = "RED"
    GREEN = "GREEN"
    ERROR = "ERROR"
    SKIPPED = "SKIPPED"


class HardeningProbe(_FrozenDTO):
    vulnerability_id: str
    probe_rule: str
    probe_target: str = ""
    outcome: ProbeOutcome = ProbeOutcome.SKIPPED
    detail: str = ""


class RedTeamVulnerability(_FrozenDTO):
    id: str = Field(description="Unique vulnerability identifier, e.g. VULN-001")
    category: RedTeamThreatCategory = Field(description="Threat classification category")
    severity: RedTeamVulnerabilitySeverity = Field(description="Vulnerability severity level")
    title: str = Field(description="Concise description of the flaw")
    description: str = Field(description="Detailed architectural or behavioral vulnerability")
    attack_vector: str = Field(description="How an adversary or pathological state exploits this")
    target_component: str = Field(default="", description="Affected module, class, or function")
    evidence_kind: AdversarialEvidenceKind = Field(
        default=AdversarialEvidenceKind.HEURISTIC_PATTERN,
        description="Which oracle produced this finding (IMP-0060)",
    )
    evidence_detail: str = Field(
        default="", description="Concrete evidence excerpt backing the finding"
    )


class RedTeamAttackReport(_FrozenDTO):
    plan_id: str = Field(description="Identifier of the target plan or ticket")
    total_vulnerabilities: int = Field(default=0, description="Total detected flaws")
    vulnerabilities: list[RedTeamVulnerability] = Field(
        default_factory=list, description="Enumerated flaws"
    )
    highest_severity: RedTeamVulnerabilitySeverity = Field(
        default=RedTeamVulnerabilitySeverity.LOW, description="Highest severity observed"
    )
    attack_narrative: str = Field(default="", description="Consolidated red team assessment")
    is_blocked: bool = Field(
        default=False, description="True if CRITICAL or HIGH severity flaws block execution"
    )
    # IMP-0054 / ADR-046: mandatory per-axis verdicts and evidence provenance.
    axes_report: dict[str, str] = Field(
        default_factory=dict,
        description="Per-axis verdict: VULNERABLE | MITIGATED | NON_APPLICABLE | UNKNOWN",
    )
    axes_unknown: list[str] = Field(
        default_factory=list, description="Axes without a definitive verdict (lowers confidence)"
    )
    evidence_sources: list[str] = Field(
        default_factory=list, description="Objective evidence sources backing NON_APPLICABLE axes"
    )
    ast_findings: list[str] = Field(
        default_factory=list,
        description="Structural AST findings from code blocks embedded in the plan (IMP-0060)",
    )
    evidence_chain: list[EvidenceRecord] = Field(
        default_factory=list,
        description="Typed provenance of every adversarial finding (IMP-0066)",
    )
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class TranscendenceHardening(_FrozenDTO):
    vulnerability_id: str = Field(description="Reference to targeted RedTeamVulnerability id")
    original_weakness: str = Field(description="Summary of the original vulnerability")
    transcendence_strategy: str = Field(
        description="Architectural synthesis resolving the weakness"
    )
    formal_invariant: str = Field(description="Formal invariant guaranteeing system immunity")
    resilience_mechanism: str = Field(
        description="Concrete implementation pattern (e.g. RLock, CircuitBreaker, Sandbox)"
    )
    template_generated: bool = Field(
        default=False,
        description="True when produced by the fixed template dictionary (cannot self-certify)",
    )
    probe: HardeningProbe | None = Field(
        default=None, description="Executable probe backing this hardening (IMP-0066)"
    )


class TranscendencePlan(_FrozenDTO):
    plan_id: str = Field(description="Plan or ticket identifier")
    hardenings: list[TranscendenceHardening] = Field(
        default_factory=list, description="Hardening mappings"
    )
    transcended_architecture: str = Field(
        default="", description="Synthesized hardened architecture description"
    )
    structural_invariants: list[str] = Field(
        default_factory=list, description="Formal invariants enforced"
    )
    residual_risk: str = Field(default="LOW", description="Estimated residual risk level")
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class ChaosProbeKind(str, Enum):
    """Executable surfaces supported by the Chaos Matrix executor (IMP-0060)."""

    DESCRIPTIVE = "DESCRIPTIVE"
    PYTEST_NODE = "PYTEST_NODE"
    AST_ASSERTION = "AST_ASSERTION"


class ChaosTestCase(_FrozenDTO):
    case_id: str = Field(description="Identifier for chaos scenario, e.g. CHAOS-001")
    vulnerability_id: str = Field(default="", description="Related vulnerability identifier")
    name: str = Field(description="Descriptive name of chaos test")
    category: str = Field(default="CHAOS", description="Category of chaos experiment")
    injection_trigger: str = Field(description="Condition or fault injected")
    expected_behavior: str = Field(
        description="Required resilient response (e.g. raises typed error, falls back, retries)"
    )
    tdd_scenario: str = Field(description="Exact pytest function test specification")
    probe_kind: ChaosProbeKind = Field(
        default=ChaosProbeKind.DESCRIPTIVE,
        description="How (if at all) this case can be executed",
    )
    probe_target: str = Field(
        default="", description="Pytest node id or '<path>::<symbol>' for AST assertions"
    )
    executable: bool = Field(
        default=False, description="True only when the case carries a runnable probe"
    )


class ChaosExecutionStatus(str, Enum):
    """Honest outcome of a chaos probe execution."""

    EXECUTED_PASS = "EXECUTED_PASS"
    EXECUTED_FAIL = "EXECUTED_FAIL"
    SKIPPED_DESCRIPTIVE = "SKIPPED_DESCRIPTIVE"
    TIMEOUT = "TIMEOUT"


class ChaosExecutionResult(_FrozenDTO):
    case_id: str = Field(description="Chaos case identifier")
    status: ChaosExecutionStatus = Field(description="Execution outcome")
    duration_ms: float = Field(default=0.0, description="Elapsed time in milliseconds")
    detail: str = Field(default="", description="Human-readable explanation")
    evidence: dict[str, Any] = Field(default_factory=dict, description="Structured evidence")


class RedTeamVerdictStatus(str, Enum):
    VERIFIED = "VERIFIED"
    HARDEN_REQUIRED = "HARDEN_REQUIRED"
    REJECTED = "REJECTED"
    BYPASSED = "BYPASSED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class AdversarialVerdict(_FrozenDTO):
    status: RedTeamVerdictStatus = Field(description="Final adversarial status")
    iterations_completed: int = Field(default=1, description="Number of dialectical rounds")
    unresolved_vulnerabilities: list[str] = Field(
        default_factory=list, description="IDs of unresolved flaws"
    )
    chaos_matrix: list[ChaosTestCase] = Field(
        default_factory=list, description="Mandatory chaos test suite for TDD"
    )
    confidence_score: float = Field(default=1.0, description="Confidence score from 0.0 to 1.0")
    evidence_digest: str = Field(
        default="", description="Digest of the evidence chain (round short-circuit, IMP-0066)"
    )
    bypassed: bool = Field(default=False, description="Whether the loop was bypassed via fast-path")
    bypass_reason: str = Field(default="", description="Reason for bypass")
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class DialecticalLoopResult(_FrozenDTO):
    plan_id: str = Field(description="Plan identifier")
    initial_attack: RedTeamAttackReport = Field(description="Phase 1.5 attack report")
    transcendence: TranscendencePlan | None = Field(
        default=None, description="Phase 1.6 transcendence plan"
    )
    re_verification: RedTeamAttackReport | None = Field(
        default=None, description="Phase 1.7 re-verification report"
    )
    verdict: AdversarialVerdict = Field(description="Consolidated adversarial verdict")
    duration_ms: float = Field(default=0.0, description="Duration of dialectical loop in ms")
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
