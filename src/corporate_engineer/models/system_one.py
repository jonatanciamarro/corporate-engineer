"""System_one DTOs of corporate-engineer, re-exported by ``corporate_engineer.models``.

Split by domain for IMP-0072 / ADR-061; the package ``__init__`` preserves the full
historical import surface.
"""

from __future__ import annotations

from typing import Any

from pydantic import Field

from corporate_engineer.models.base import _FrozenDTO

try:
    from datetime import UTC, datetime
except ImportError:
    from datetime import datetime, timezone

    UTC = timezone.utc  # noqa: UP017 # type: ignore[assignment]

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
