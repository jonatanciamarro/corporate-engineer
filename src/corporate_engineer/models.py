"""
Domain models and DTO contracts for Corporate Autonomous Engineer.
"""

try:
    from datetime import UTC, datetime
except ImportError:
    from datetime import datetime, timezone

    UTC = timezone.utc  # noqa: UP017 # type: ignore[assignment]
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, computed_field


class _FrozenDTO(BaseModel):
    """Base contract/report/state DTO enforcing strict Pydantic v2 immutability (IMP-0040)."""

    model_config = ConfigDict(frozen=True)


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
    adversarial_verdict: "AdversarialVerdict | None" = None
    chaos_matrix: list["ChaosTestCase"] = Field(default_factory=list)
    structural_invariants: list[str] = Field(default_factory=list)
    phase_history: list[str] = Field(default_factory=list)
    gate_1_advisory: "GateAdvisoryReport | None" = None
    gate_2_advisory: "GateAdvisoryReport | None" = None
    gate_history: list["GateHumanDecision"] = Field(default_factory=list)
    needs_human_approval: bool = False
    error: str | None = None


class MCPToolCall(_FrozenDTO):
    server_name: str
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class MCPToolResult(_FrozenDTO):
    tool_name: str
    is_error: bool
    content: str


class NodeExecutionResult(_FrozenDTO):
    node_name: str
    success: bool
    result: Any = None
    error: str | None = None
    duration_seconds: float = 0.0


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


# ==============================================================================
# IMP-0051 / ADR-045: Skill Routing & Active Learning DTO Models
# ==============================================================================

DEFAULT_ACTIVE_LEARNING_FLOOR: float = 0.65


class SkillRouteCandidate(_FrozenDTO):
    """Single skill candidate ranked by the System-One skill router."""

    name: str = Field(description="Skill name from SKILL.md frontmatter")
    bucket: str = Field(description="DAILY (.agents/skills) or LIBRARY (.agents/skills-library)")
    description: str = Field(default="", description="Skill description from frontmatter")
    path: str = Field(default="", description="Workspace-relative path to the skill folder")
    score: float = Field(default=0.0, description="Lexical or semantic ranking score")
    engine_name: str = Field(default="lexical", description="Engine that produced the score")


class SkillRouteReport(_FrozenDTO):
    """Top-k skill routing result for a prompt (IMP-0051)."""

    prompt: str = Field(default="", description="Prompt used for routing")
    candidates: list[SkillRouteCandidate] = Field(default_factory=list)
    total_indexed: int = Field(default=0, description="Total skills indexed across buckets")
    engine_name: str = Field(default="lexical", description="Engine used for final ranking")
    fallback_reason: str | None = None
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class ActiveLearningSample(_FrozenDTO):
    """Low-confidence decision captured for future System-One retraining (IMP-0051)."""

    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    decision_type: str = Field(default="choice", description="choice | noul | score")
    target: str = Field(default="", description="Router method or decision target")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    engine_name: str = Field(default="", description="Engine that produced the decision")
    state_preview: str = Field(default="", description="Truncated, secret-masked decision state")
    fallback_reason: str | None = None


class ActiveLearningReport(_FrozenDTO):
    """Aggregated summary of persisted low-confidence samples (IMP-0051)."""

    total_samples: int = Field(default=0)
    by_engine: dict[str, int] = Field(default_factory=dict)
    by_decision_type: dict[str, int] = Field(default_factory=dict)
    below_floor_count: int = Field(default=0)
    threshold: float = Field(default=DEFAULT_ACTIVE_LEARNING_FLOOR)
    output_path: str = Field(default="", description="Path of the summarized JSONL file")
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class EvaluationAxisScore(_FrozenDTO):
    axis_name: str
    score: float
    weight: float
    violations: list[str] = Field(default_factory=list)
    passed: bool = True


class SemanticEvaluationReport(_FrozenDTO):
    target_path: str
    axes: list[EvaluationAxisScore] = Field(default_factory=list)
    total_files_evaluated: int = 0
    total_functions_evaluated: int = 0
    min_passing_score: float = 80.0
    composite_score: float = 0.0
    letter_grade: str = "A"
    passed_gate: bool = True
    total_violations: int = 0

    def model_post_init(self, context: Any, /) -> None:
        if self.axes:
            total_weight = sum(a.weight for a in self.axes)
            if total_weight > 0:
                object.__setattr__(
                    self,
                    "composite_score",
                    round(sum(a.score * a.weight for a in self.axes) / total_weight, 2),
                )
            object.__setattr__(self, "total_violations", sum(len(a.violations) for a in self.axes))

        if self.composite_score >= 90.0:
            letter = "A"
        elif self.composite_score >= 80.0:
            letter = "B"
        elif self.composite_score >= 70.0:
            letter = "C"
        else:
            letter = "F"

        object.__setattr__(self, "letter_grade", letter)
        object.__setattr__(self, "passed_gate", self.composite_score >= self.min_passing_score)


class ImpactNode(_FrozenDTO):
    symbol: str
    file_path: str
    depth: int = 1
    impact_type: str = "DIRECT"  # DIRECT | TRANSITIVE
    relationship: str = "CALLS"  # CALLS | IMPORTS | INHERITS


class BlastRadiusReport(_FrozenDTO):
    target: str
    target_type: str = "SYMBOL"  # SYMBOL | FILE
    total_impacted_files: int = 0
    total_impacted_symbols: int = 0
    impacted_nodes: list[ImpactNode] = Field(default_factory=list)
    affected_tests: list[str] = Field(default_factory=list)
    recommended_test_command: str = "pytest"


class AgentSpan(BaseModel):
    """Mutable runtime telemetry span handle populated between start_span() and end_span()."""

    trace_id: str
    span_id: str
    parent_span_id: str | None = None
    name: str
    start_time_iso: str
    end_time_iso: str | None = None
    duration_ms: float = 0.0
    status: str = "OK"  # OK | ERROR | UNSET
    attributes: dict[str, Any] = Field(default_factory=dict)
    events: list[dict[str, Any]] = Field(default_factory=list)
    error_message: str | None = None


class TraceReport(_FrozenDTO):
    trace_id: str
    root_span_name: str = "workflow.root"
    total_spans: int = 0
    total_duration_ms: float = 0.0
    total_tokens: int = 0
    spans: list[AgentSpan] = Field(default_factory=list)
    status: str = "OK"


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


class ChoiceDecision(_FrozenDTO):
    choice: str
    confidence: float = Field(ge=0.0, le=1.0)
    probabilities: dict[str, float] = Field(default_factory=dict)
    rationale: str | None = None
    engine_name: str = "heuristic"
    fallback_reason: str | None = None


class NoulDecision(_FrozenDTO):
    decision: bool
    probability: float = Field(ge=0.0, le=1.0)
    rationale: str | None = None
    engine_name: str = "heuristic"
    fallback_reason: str | None = None


class ScoreDecision(_FrozenDTO):
    score: int | float
    level: str | None = None
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    rationale: str | None = None
    engine_name: str = "heuristic"
    fallback_reason: str | None = None


class SystemOneReport(_FrozenDTO):
    task: str
    engine_name: str = "heuristic"
    fallback_reason: str | None = None
    duration_ms: float = 0.0
    choices: dict[str, ChoiceDecision] = Field(default_factory=dict)
    nouls: dict[str, NoulDecision] = Field(default_factory=dict)
    scores: dict[str, ScoreDecision] = Field(default_factory=dict)
    suggested_agent: str | None = None
    risk_level: str = "LOW"  # LOW | MEDIUM | HIGH | CRITICAL
    requires_human_approval: bool = False


class TrainingSample(_FrozenDTO):
    instruction: str = Field(min_length=1)
    input: str = ""
    output: str = Field(min_length=1)
    task_type: str = "classification"  # classification | noul | score
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetReport(_FrozenDTO):
    total_samples: int = 0
    task_distribution: dict[str, int] = Field(default_factory=dict)
    source: str = "corporate-engineer-synthetic"
    export_path: str = ""
    hash_sha256: str = ""


class DatasetExportConfig(_FrozenDTO):
    format: str = "jsonl"  # jsonl | alpaca | chatml
    include_metadata: bool = True
    train_test_split: float = 0.8


class RepoDatasetSourceStats(_FrozenDTO):
    git_commits_scanned: int = 0
    adrs_scanned: int = 0
    backlog_items_scanned: int = 0
    secrets_redacted_or_dropped: int = 0
    duplicates_removed: int = 0


class RepoExtractionReport(_FrozenDTO):
    total_samples: int = 0
    split_counts: dict[str, int] = Field(default_factory=dict)
    task_distribution: dict[str, int] = Field(default_factory=dict)
    source_stats: RepoDatasetSourceStats = Field(default_factory=RepoDatasetSourceStats)
    export_paths: dict[str, str] = Field(default_factory=dict)
    hash_sha256: str = ""
    warnings: list[str] = Field(default_factory=list)


class EvalCase(_FrozenDTO):
    """Single holdout evaluation case loaded from a JSONL split (IMP-0054)."""

    instruction: str = Field(default="", description="Task instruction")
    case_input: str = Field(default="", alias="input", description="Case input state")
    expected_output: str = Field(default="", alias="output", description="Expected output label")
    task_type: str = Field(default="noul", description="Decision task type")
    metadata: dict[str, Any] = Field(default_factory=dict)


class CalibrationBin(_FrozenDTO):
    """Confidence calibration bin for reliability diagrams (IMP-0054)."""

    lower: float = Field(description="Bin lower bound (inclusive)")
    upper: float = Field(description="Bin upper bound (exclusive, last bin inclusive)")
    confidence_mean: float = Field(description="Mean declared confidence inside the bin")
    accuracy: float = Field(description="Observed accuracy inside the bin")
    count: int = Field(description="Number of cases inside the bin")


class EngineEvalStats(_FrozenDTO):
    """Per-engine evaluation statistics over a frozen split (IMP-0054)."""

    accuracy: float = Field(default=0.0, description="Overall accuracy [0, 1]")
    ece: float = Field(default=0.0, description="Expected calibration error [0, 1]")
    predicted: int = Field(default=0, description="Cases evaluated")
    correct: int = Field(default=0, description="Cases predicted correctly")
    calibration: list[CalibrationBin] = Field(default_factory=list)
    true_positive: int = Field(default=0, description="Positive label predicted as positive")
    false_positive: int = Field(default=0, description="Negative label predicted as positive")
    true_negative: int = Field(default=0, description="Negative label predicted as negative")
    false_negative: int = Field(default=0, description="Positive label predicted as negative")
    roc_auc: float | None = Field(
        default=None,
        description=(
            "AUC of declared confidence separating correct from incorrect predictions; "
            "None when undefined (no positives/negatives or no probabilities). "
            "Below 0.5 means confidence is anti-correlated with correctness."
        ),
    )
    brier_score: float | None = Field(
        default=None,
        description="Mean squared error between declared confidence and correctness (None if empty)",
    )
    orientation_warning: str | None = Field(
        default=None,
        description="Populated when roc_auc < 0.5, i.e. the confidence signal looks inverted",
    )


class EvalReport(_FrozenDTO):
    """Reproducible holdout evaluation report over a frozen split (IMP-0054 / ADR-046)."""

    total_cases: int = Field(default=0, description="Cases loaded from the split")
    excluded_non_applicable: int = Field(
        default=0,
        description=(
            "Cases dropped before scoring because their metadata.target is not answerable "
            "by the binary risk question (IMP-0056)"
        ),
    )
    engines: dict[str, EngineEvalStats] = Field(
        default_factory=dict, description="Per-engine statistics (incl. majority_baseline)"
    )
    skipped_engines: dict[str, str] = Field(
        default_factory=dict, description="Engines not evaluated, with structured reasons"
    )
    split_path: str = Field(default="", description="Frozen split file path")
    split_sha256: str = Field(default="", description="SHA-256 of the split contents")
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class FailureActionDecision(_FrozenDTO):
    action: str  # retry | rollback | dispatch_agent
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    target_agent: str | None = None
    rationale: str | None = None
    engine_name: str = "heuristic"
    fallback_reason: str | None = None


class ContextPruningReport(_FrozenDTO):
    original_symbols_count: int = 0
    pruned_symbols_count: int = 0
    original_tokens_estimate: int = 0
    pruned_tokens_estimate: int = 0
    savings_percentage: float = 0.0
    retained_symbols: list[str] = Field(default_factory=list)
    engine_name: str = "heuristic"
    fallback_reason: str | None = None


class MCPTransportKind(str, Enum):
    """Resolved transport backing a hub server (IMP-0061 / ADR-056)."""

    STDIO = "STDIO"
    SSE = "SSE"
    IN_PROCESS = "IN_PROCESS"
    UNAVAILABLE = "UNAVAILABLE"


class MCPServerDefinition(_FrozenDTO):
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    transport: str = "stdio"  # stdio | sse
    url: str | None = None
    bearer_token: str | None = None
    enabled: bool = True
    max_failures: int = 3
    reset_timeout_seconds: float = 30.0


class MCPConfigFile(_FrozenDTO):
    mcpServers: dict[str, MCPServerDefinition] = Field(default_factory=dict)


class MCPNamespacedTool(_FrozenDTO):
    server_name: str
    tool_name: str
    namespaced_name: str
    description: str = ""
    input_schema: dict[str, Any] = Field(default_factory=dict)


class MCPHubStatus(_FrozenDTO):
    total_servers: int = 0
    active_servers: list[str] = Field(default_factory=list)
    circuit_states: dict[str, str] = Field(default_factory=dict)
    total_tools: int = 0
    tools_by_server: dict[str, int] = Field(default_factory=dict)
    transport_kinds: dict[str, str] = Field(
        default_factory=dict, description="Resolved transport per server (IMP-0061)"
    )
    unavailable_servers: list[str] = Field(
        default_factory=list, description="Servers without any real transport"
    )


class FixDetail(_FrozenDTO):
    file_path: str
    rule_name: str
    line_number: int = 1
    description: str
    original_snippet: str = ""
    fixed_snippet: str = ""


class FixReport(_FrozenDTO):
    total_files_analyzed: int = 0
    files_modified: int = 0
    fixes_applied: list[FixDetail] = Field(default_factory=list)
    dry_run: bool = False
    system_one_risk: str = "LOW"
    success: bool = True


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


class EngineLatencyStats(_FrozenDTO):
    p50_ms: float = 0.0
    p95_ms: float = 0.0
    p99_ms: float = 0.0
    mean_ms: float = 0.0
    min_ms: float = 0.0
    max_ms: float = 0.0


class EngineBenchmarkResult(_FrozenDTO):
    engine_name: str
    total_samples: int = 0
    successful_runs: int = 0
    failed_runs: int = 0
    accuracy_percent: float = 0.0
    latency: EngineLatencyStats = Field(default_factory=EngineLatencyStats)
    throughput_rps: float = 0.0
    memory_rss_mb: float | None = None
    per_mode_accuracy: dict[str, float] = Field(default_factory=dict)
    error_summary: list[str] = Field(default_factory=list)


class BenchmarkReport(_FrozenDTO):
    timestamp: str
    dataset_path: str
    sample_count: int = 0
    iterations: int = 1
    engines: dict[str, EngineBenchmarkResult] = Field(default_factory=dict)
    winner_latency: str = ""
    winner_accuracy: str = ""
    recommendations: list[str] = Field(default_factory=list)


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


class LoraDomain(str, Enum):
    MOTION_REMOTION = "MOTION_REMOTION"
    MOTION_MANIM = "MOTION_MANIM"
    MOTION_BLENDER = "MOTION_BLENDER"
    TOOL_CALLING = "TOOL_CALLING"


class LoraTrainingSample(_FrozenDTO):
    id: str
    domain: LoraDomain
    system_instruction: str = ""
    user_prompt: str
    target_response: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    is_valid: bool = True
    syntax_errors: list[str] = Field(default_factory=list)


class LoraDatasetConfig(_FrozenDTO):
    domains: list[LoraDomain] = Field(
        default_factory=lambda: [
            LoraDomain.MOTION_REMOTION,
            LoraDomain.MOTION_MANIM,
            LoraDomain.MOTION_BLENDER,
            LoraDomain.TOOL_CALLING,
        ]
    )
    samples_per_domain: int = 10
    train_split_ratio: float = Field(default=0.8, gt=0.0, lt=1.0)
    seed: int = 42
    sanitize_secrets: bool = True
    darkfactory_aesthetic: bool = True


class LoraValidationReport(_FrozenDTO):
    total_samples: int
    valid_samples: int
    invalid_samples: int
    domain_breakdown: dict[str, int] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    is_approved: bool = True


class LoraExportResult(_FrozenDTO):
    train_file: str
    validation_file: str
    train_count: int
    validation_count: int
    estimated_tokens: int
    success: bool = True
    sanitized_secrets_count: int = 0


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
    adversarial_verdict: "AdversarialVerdict | None" = Field(
        default=None,
        description="Optional Red Team + Transcendence verdict for medium/high risk tasks",
    )
    dialectical_summary: str = Field(
        default="",
        description="Compact dialectical hardening and chaos summary for hooks and plans",
    )
    staff_brief: "StaffBriefReport | None" = Field(
        default=None,
        description="Optional adaptive Staff Tech Lead & Mentor brief for learning and interview prep",
    )
    staff_brief_summary: str = Field(
        default="",
        description="Compact Staff Mentor tag for PreInvocation hooks and plans",
    )
    frontier_advisory: "GateAdvisoryReport | None" = Field(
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


# ==============================================================================
# IMP-0026: Tri-Phase Adversarial Loop DTO Models (ADR-028)
# ==============================================================================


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


# ==============================================================================
# IMP-0029: Continuous Capability Auto-Wiring DTO Models (ADR-028)
# ==============================================================================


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


# ==============================================================================
# IMP-0042: Native Stdio MCP Server DTO Models (ADR-036)
# ==============================================================================


class MCPServerToolSpec(_FrozenDTO):
    """Specification for a single tool exposed by CorporateEngineerMCPServer."""

    name: str = Field(description="MCP tool identifier")
    description: str = Field(description="Human/agent-readable tool purpose")
    mutating: bool = Field(default=False, description="Whether the tool can modify workspace files")
    input_schema: dict[str, Any] = Field(
        default_factory=dict, description="JSON Schema defining expected tool arguments"
    )


class MCPServerCapabilitiesReport(_FrozenDTO):
    """Runtime capability report for CorporateEngineerMCPServer."""

    server_name: str = Field(default="corporate-engineer-mcp", description="MCP server identifier")
    protocol_version: str = Field(
        default="2024-11-05", description="Supported MCP JSON-RPC protocol version"
    )
    workspace_root: str = Field(description="Confined absolute workspace root")
    allow_mutations: bool = Field(default=False, description="Whether mutating tools are enabled")
    registered_tools: list[str] = Field(
        default_factory=list, description="Tool names exposed under current policy"
    )


# ==============================================================================
# IMP-0045: Staff Tech Lead & Mentor Engine DTO Models (ADR-038)
# ==============================================================================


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
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class FallbackEvent(_FrozenDTO):
    """Structured telemetry event emitted whenever any component degrades to a fallback."""

    event: str = Field(default="fallback_triggered", description="Canonical event type")
    component: str = Field(description="Originating module or subsystem identifier")
    primary: str = Field(description="Primary engine, binary, or path attempted")
    fallback: str = Field(description="Fallback target activated")
    reason: str = Field(description="Explicit failure or degradation reason")
    action_required: str = Field(
        default="", description="Actionable remediation step for operator or developer"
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


AgentState.model_rebuild()
AnticipationPlan.model_rebuild()
