"""Orchestration DTOs of corporate-engineer, re-exported by ``corporate_engineer.models``.

Split by domain for IMP-0072 / ADR-061; the package ``__init__`` preserves the full
historical import surface.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from corporate_engineer.models.adversarial import (
    AdversarialVerdict,
    ChaosTestCase,
    DialecticalLoopResult,
)
from corporate_engineer.models.base import _FrozenDTO
from corporate_engineer.models.quality import (
    EnvironmentDoctorReport,
)

try:
    from datetime import UTC, datetime
except ImportError:
    from datetime import datetime, timezone

    UTC = timezone.utc  # noqa: UP017 # type: ignore[assignment]


class TaskInput(_FrozenDTO):
    ticket_id: str
    description: str
    workspace_path: str
    max_iterations: int = 20
    model_name: str = "gpt-4o"


class CodeDiff(_FrozenDTO):
    file_path: str
    original_content: str | None = None
    new_content: str
    explanation: str


class TestResult(_FrozenDTO):
    __test__ = False
    command: str
    exit_code: int
    stdout: str
    stderr: str
    passed: bool
    failures_detected: list[str] = Field(default_factory=list)
    simulated: bool = False


class AgentState(_FrozenDTO):
    task: TaskInput
    plan: str | None = None
    contracts: dict[str, Any] = Field(default_factory=dict)
    test_files: list[str] = Field(default_factory=list)
    code_changes: list[CodeDiff] = Field(default_factory=list)
    test_results: list[TestResult] = Field(default_factory=list)
    iteration_count: int = 0
    phase: str = "PLANNING"  # PLANNING -> RED_TEAM -> TRANSCENDENCE -> REVERIFY -> TDD -> IMPLEMENT -> AUDIT -> DELIVER
    adversarial_verdict: AdversarialVerdict | None = None
    chaos_matrix: list[ChaosTestCase] = Field(default_factory=list)
    structural_invariants: list[str] = Field(default_factory=list)
    phase_history: list[str] = Field(default_factory=list)
    gate_1_advisory: GateAdvisoryReport | None = None
    gate_2_advisory: GateAdvisoryReport | None = None
    gate_history: list[GateHumanDecision] = Field(default_factory=list)
    needs_human_approval: bool = False
    error: str | None = None


class NodeExecutionResult(_FrozenDTO):
    node_name: str
    success: bool
    result: Any = None
    error: str | None = None
    duration_seconds: float = 0.0


class SwarmMember(BaseModel):
    """Mutable runtime worker handle updated under RLock during SwarmCoordinator dispatch."""

    agent_id: str
    role: str
    task_prompt: str = ""
    allowed_tools: list[str] = Field(default_factory=list)
    status: str = "IDLE"  # IDLE, WORKING, COMPLETED, FAILED
    role_contract: str = ""
    selected_skills: list[str] = Field(default_factory=list)


class SwarmExecutionKind(str, Enum):
    """How a swarm task result was produced (IMP-0061 / ADR-056)."""

    AGENT_EXECUTED = "AGENT_EXECUTED"
    STATIC_PROXY = "STATIC_PROXY"
    SKIPPED = "SKIPPED"


class SwarmGateOutcome(str, Enum):
    """Consensus effect attached to a pipeline Gate (IMP-0067 / ADR-060)."""

    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    INSUFFICIENT = "INSUFFICIENT"


class SwarmTaskResult(_FrozenDTO):
    agent_id: str
    role: str
    output: str
    success: bool
    status: str = "COMPLETED"
    execution_time_ms: float = 0.0
    tools_called: list[str] = Field(default_factory=list)
    error: str | None = None
    execution_kind: SwarmExecutionKind = SwarmExecutionKind.STATIC_PROXY
    selected_skills: list[str] = Field(default_factory=list)


class SwarmGoalReport(_FrozenDTO):
    goal: str
    swarm_name: str
    total_agents: int = 0
    successful_tasks: int = 0
    failed_tasks: int = 0
    skipped_tasks: int = 0
    execution_mode: str = "deterministic-analyzer"
    aggregated_consensus: str = ""
    results: list[SwarmTaskResult] = Field(default_factory=list)
    execution_time_ms: float = 0.0
    recommendations: list[str] = Field(default_factory=list)
    agent_executed_tasks: int = 0
    static_proxy_tasks: int = 0


class SwarmLLMVerdict(str, Enum):
    """Structured first-line verdict emitted by an LLM swarm role (IMP-0078)."""

    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class SwarmLLMSettings(_FrozenDTO):
    """Resolved settings for the LLM-backed swarm executor (IMP-0078 / ADR-064).

    Carries no credential: transport runs through the local OpenCode server,
    which owns provider authentication, so no API key ever enters the DTO.
    """

    enabled: bool = False
    provider: str = "opencode"
    model_ref: str = "opencode/deepseek-v4.1-flash-free#low"
    cli_path: str = ""
    timeout_s: float = 30.0


class RevisedPromptSpec(_FrozenDTO):
    raw_prompt: str
    target_domain: str = "general"
    core_intent: str = ""
    functional_requirements: list[str] = Field(default_factory=list)
    non_functional_requirements: list[str] = Field(default_factory=list)
    affected_modules: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)
    tdd_test_scenarios: list[str] = Field(default_factory=list)
    metaprompt: str = ""
    confidence_score: float = 0.0
    is_bypassed: bool = False
    bypass_reason: str | None = None
    timestamp: str = ""


class RunExecutionStatus(str, Enum):
    """Honest outcome of a Corp-Pipeline graph execution (IMP-0062 / ADR-057)."""

    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    AUDIT_FAILED = "AUDIT_FAILED"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    GATE_1_DENIED = "GATE_1_DENIED"
    GATE_2_DENIED = "GATE_2_DENIED"
    GATE_REPROMPT_LIMIT = "GATE_REPROMPT_LIMIT"
    DRY_RUN_SIMULATED = "DRY_RUN_SIMULATED"
    SIMULATED_NO_EXECUTOR = "SIMULATED_NO_EXECUTOR"


class RunExecutionReport(_FrozenDTO):
    ticket_id: str
    task_description: str
    status: RunExecutionStatus = RunExecutionStatus.SUCCESS
    final_phase: str = "DELIVER"
    iterations: int = 0
    checkpoints_created: list[str] = Field(default_factory=list)
    refined_plan: str | None = None
    test_files: list[str] = Field(default_factory=list)
    code_changes_count: int = 0
    audit_passed: bool = True
    is_simulated: bool = False
    warnings: list[str] = Field(default_factory=list)
    duration_seconds: float = 0.0
    trace_id: str | None = None
    dry_run: bool = False
    details: dict[str, Any] = Field(default_factory=dict)


class AnticipationStep(_FrozenDTO):
    step_index: int = Field(
        ge=1, description="Index of the anticipation step (1 for immediate, 2 for subsequent)"
    )
    phase: str = Field(
        description="Pipeline phase, e.g. PLANNING, CONTRACT/TDD, IMPLEMENT, AUDIT, DELIVER"
    )
    action: str = Field(description="Concise description of the recommended action")
    rationale: str = Field(
        default="", description="Why this step is critical before moving forward"
    )
    target_files: list[str] = Field(
        default_factory=list, description="Files expected to be created or modified"
    )
    tdd_scenario: str = Field(default="", description="Shift-Left TDD scenario to prove behavior")


class AnticipationPlan(_FrozenDTO):
    raw_prompt: str
    target_domain: str = Field(
        default="orchestrator", description="Target domain detected by context refiner"
    )
    risk_level: str = Field(default="LOW", description="Risk level (LOW, MEDIUM, HIGH)")
    recommended_agents: list[str] = Field(
        default_factory=list, description="Subagents mapped to execute the task"
    )
    step_immediate_1: AnticipationStep = Field(
        description="Step 1: Immediate action (e.g. contracts, ADR, TDD red test)"
    )
    step_subsequent_2: AnticipationStep = Field(
        description="Step 2: Subsequent action (e.g. implementation, blast radius, audit)"
    )
    blast_radius_estimate: list[str] = Field(
        default_factory=list, description="Files likely affected downstream"
    )
    structured_metaprompt: str = Field(
        default="", description="Refined metaprompt guidance for LLM execution"
    )
    adversarial_verdict: AdversarialVerdict | None = Field(
        default=None,
        description="Optional Red Team + Transcendence verdict for medium/high risk tasks",
    )
    dialectical_result: DialecticalLoopResult | None = Field(
        default=None,
        description="Single-source dialectical loop result reused by Phases 1.5-1.7 (IMP-0141)",
    )
    dialectical_summary: str = Field(
        default="",
        description="Compact dialectical hardening and chaos summary for hooks and plans",
    )
    staff_brief: StaffBriefReport | None = Field(
        default=None,
        description="Optional adaptive Staff Tech Lead & Mentor brief for learning and interview prep",
    )
    staff_brief_summary: str = Field(
        default="",
        description="Compact Staff Mentor tag for PreInvocation hooks and plans",
    )
    frontier_advisory: GateAdvisoryReport | None = Field(
        default=None,
        description="Automatic Frontier Staff Advisor Gate 1 assessment (o-que-voce-faria)",
    )
    frontier_advisory_summary: str = Field(
        default="",
        description="Compact Frontier Advisor tag for PreInvocation hooks and plans",
    )
    fallback_warnings: list[str] = Field(
        default_factory=list,
        description="Explicit fallback warnings captured during anticipation",
    )
    doctor_summary: str = Field(
        default="",
        description="Compact EnvironmentDoctor status/remediation summary",
    )
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class StaffMentorDepth(str, Enum):
    """Adaptive pedagogical depth controlled by task risk level."""

    QUICK_TIP = "QUICK_TIP"
    FULL_STAFF_DOSSIER = "FULL_STAFF_DOSSIER"


class LaymanAnalogyBlock(_FrozenDTO):
    """Layer 1: Intuitive everyday analogy bridging mental models to code."""

    title: str = Field(description="Analogy title")
    everyday_analogy: str = Field(description="Plain-language physical or everyday analogy")
    code_bridge: str = Field(description="Direct bridge from the analogy to the codebase decision")


class ProductionTipBlock(_FrozenDTO):
    """Layer 2: Deep technical X-ray, practical production trick, and pitfall."""

    title: str = Field(description="Technical lesson or trick title")
    deep_explanation: str = Field(description="Under-the-hood runtime/architecture explanation")
    production_trick: str = Field(description="Actionable Senior/Staff engineering trick")
    pitfall_to_avoid: str = Field(description="Common production failure or anti-pattern to avoid")


class InterviewDefenseBlock(_FrozenDTO):
    """Layer 3: Senior/Staff job interview defense in STAR/Trade-off format + follow-ups."""

    star_narrative: str = Field(description="Structured STAR/CAR interview response")
    chosen_approach: str = Field(description="Selected architectural/code strategy")
    rejected_alternative: str = Field(
        description="Rejected alternative and explicit trade-off reason"
    )
    invariant_protected: str = Field(description="Core system invariant preserved by the choice")
    follow_up_questions: list[str] = Field(
        default_factory=list,
        description="Sharp Staff-level follow-up questions an interviewer would ask next",
    )


class StaffQuizQuestion(_FrozenDTO):
    """Active Recall challenge for optional Gate 2 mock Staff Tech Lead interview."""

    question_id: str = Field(description="Deterministic quiz identifier")
    prompt: str = Field(description="Single focused Staff interview question anchored in the task")
    expected_rubric: list[str] = Field(
        default_factory=list, description="Key concepts expected in a Staff-bar answer"
    )
    target_level: str = Field(default="Senior/Staff", description="Calibration bar for grading")


class StaffQuizFeedback(_FrozenDTO):
    """Staff Tech Lead calibration grading for a user's active-recall answer."""

    question_id: str = Field(description="Evaluated quiz identifier")
    score_out_of_10: float = Field(description="Calibration score from 0.0 to 10.0")
    passed_staff_bar: bool = Field(description="Whether the answer meets Senior/Staff bar")
    strengths: list[str] = Field(default_factory=list, description="Observed strong points")
    gaps_for_staff: list[str] = Field(default_factory=list, description="Missing Staff signals")
    polished_answer: str = Field(description="Upgraded Staff-level version of the answer")


class StaffBriefReport(_FrozenDTO):
    """Consolidated adaptive Staff Tech Lead & Mentor report."""

    topic: str = Field(description="Evaluated task, decision, or architecture topic")
    domain: str = Field(default="architecture", description="Classified engineering domain")
    risk_level: str = Field(default="MEDIUM", description="Risk tier governing adaptive depth")
    depth: StaffMentorDepth = Field(description="Adaptive depth applied")
    evidence_summary: str = Field(
        default="", description="Deterministic AST/BlastRadius/RedTeam evidence summary"
    )
    analogy: LaymanAnalogyBlock | None = Field(
        default=None, description="Layer 1 layman analogy (omitted on QUICK_TIP)"
    )
    production_tips: list[ProductionTipBlock] = Field(
        default_factory=list, description="Layer 2 deep explanations and practical tricks"
    )
    interview_defense: InterviewDefenseBlock | None = Field(
        default=None, description="Layer 3 interview defense (omitted on QUICK_TIP)"
    )
    quiz_challenge: StaffQuizQuestion | None = Field(
        default=None, description="Optional Active Recall interview question for Gate 2"
    )
    context_source: str = Field(
        default="template",
        description=(
            "Where the pedagogical content came from: 'ast' (derived from the target "
            "files) or 'template' (labeled fallback)"
        ),
    )
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class GatePhase(str, Enum):
    """Pipeline human approval gate identifier."""

    GATE_1 = "GATE_1"
    GATE_2 = "GATE_2"


class HumanGateAction(str, Enum):
    """Permitted human or advisor decision at Gate 1 and Gate 2."""

    CONFIRM = "CONFIRM"
    DENY = "DENY"
    REPROMPT = "REPROMPT"


class GateAdvisoryReport(_FrozenDTO):
    """Structured o-que-voce-faria advisory generated at Gate 1 or Gate 2 (IMP-0059)."""

    gate_phase: GatePhase = Field(description="Pipeline gate evaluated (GATE_1 or GATE_2)")
    ticket_id: str = Field(description="Ticket or demand identifier")
    agency_degree: int = Field(
        default=1, ge=0, le=4, description="Selected Agency Ladder step (0..4)"
    )
    recommended_action: HumanGateAction = Field(
        description="Advisor recommendation for the gate: CONFIRM, DENY, or REPROMPT"
    )
    physics_and_invariants: str = Field(
        description="Bottleneck, failure cascade, and theoretical invariants"
    )
    boring_tech_check: str = Field(description="Deterministic Degrau 0/1 baseline assessment")
    decision_t0: str = Field(description="Unequivocal t0 architectural or delivery recommendation")
    pareto_summary: str = Field(
        description="Pareto frontier comparison vs simpler and heavier alternatives"
    )
    falsification_triggers: list[str] = Field(
        default_factory=list,
        description="Observable numeric triggers that invalidate the t0 decision",
    )
    eval_and_redteam_plan: str = Field(
        description="Eval-first verification, Red Team attack, and rollback strategy"
    )
    epistemic_labels: list[str] = Field(
        default_factory=list,
        description="Epistemic tags applied to claims in the advisory",
    )
    evidence_files: list[str] = Field(
        default_factory=list,
        description="Workspace files analyzed via AST/BlastRadius",
    )
    human_prompt_summary: str = Field(
        description="Concise binary/reprompt question presented to the human"
    )
    mentor_summary: str = Field(
        default="",
        description="Compact Staff Mentor tag attached to every gate (ADR-053)",
    )
    swarm_executed: bool = Field(
        default=False, description="True when the swarm review ran at this gate (IMP-0067)"
    )
    swarm_outcome: SwarmGateOutcome = Field(
        default=SwarmGateOutcome.INSUFFICIENT, description="Swarm consensus outcome"
    )
    swarm_consensus_summary: str = Field(
        default="", description="Compact swarm consensus attached to the gate"
    )
    swarm_roles_skipped: int = Field(default=0, description="Roles skipped during the swarm review")
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class GateHumanDecision(_FrozenDTO):
    """Recorded human decision at a pipeline gate (IMP-0059)."""

    gate_phase: GatePhase = Field(description="Gate where the decision occurred")
    action: HumanGateAction = Field(description="CONFIRM, DENY, or REPROMPT")
    new_prompt: str = Field(default="", description="Replacement prompt when action is REPROMPT")
    decided_by: str = Field(default="human", description="Actor recording the decision")
    rationale: str = Field(default="", description="Optional justification")
    auto_approved: bool = Field(
        default=False, description="True when approved by the explicit non-interactive flag"
    )
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class SysInitProbeStatus(str, Enum):
    """Outcome status of a single UniversalSysInitEngine probe (IMP-0057 / ADR-050)."""

    PASS = "PASS"
    FIXED = "FIXED"
    WARN = "WARN"
    FAIL = "FAIL"
    SKIPPED = "SKIPPED"


class SysInitCheckResult(_FrozenDTO):
    """Immutable evidence record for one /sysinit subsystem probe."""

    probe_id: str = Field(description="Canonical probe identifier")
    name: str = Field(description="Human-readable subsystem name")
    status: SysInitProbeStatus = Field(description="Observed probe status")
    duration_ms: float = Field(default=0.0, description="Measured wall-clock duration in ms")
    detail: str = Field(default="", description="Concise factual diagnostic summary")
    evidence: dict[str, Any] = Field(
        default_factory=dict, description="Structured probe measurements"
    )
    remediation_action: str = Field(
        default="", description="Concrete follow-up action when status is WARN or FAIL"
    )


class SysInitReport(_FrozenDTO):
    """Consolidated multi-harness wake-up report produced by UniversalSysInitEngine."""

    workspace_root: str
    overall_status: str = "READY"  # READY | REMEDIATED | DEGRADED | BLOCKED
    active_branch: str = ""
    state_branch: str = ""
    state_md_synced: bool = False
    git_dirty_count: int = 0
    ahead_behind: str = ""
    doctor_report: EnvironmentDoctorReport | None = None
    onnx_probe_engine: str = ""
    onnx_probe_fallback: str = ""
    mcp_handshake_ok: bool = False
    mcp_tools_count: int = 0
    expected_mcp_tools_count: int = 0
    mcp_tool_names: list[str] = Field(default_factory=list)
    harness_adapters_present: list[str] = Field(default_factory=list)
    checks: list[SysInitCheckResult] = Field(default_factory=list)
    auto_fixed_count: int = 0
    pending_actions: list[str] = Field(default_factory=list)
    duration_ms: float = 0.0
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
