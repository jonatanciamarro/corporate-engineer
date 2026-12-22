"""Eval DTOs of corporate-engineer, re-exported by ``corporate_engineer.models``.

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
    accuracy_ci_low: float | None = Field(
        default=None, description="Bootstrap 95% CI lower bound for accuracy (IMP-0074)"
    )
    accuracy_ci_high: float | None = Field(
        default=None, description="Bootstrap 95% CI upper bound for accuracy (IMP-0074)"
    )


class PairedComparison(_FrozenDTO):
    """Exact McNemar test between an engine and a baseline on the same cases (IMP-0074)."""

    engine: str
    baseline: str
    engine_only_correct: int = Field(
        default=0, description="Discordant pairs where only the engine is correct"
    )
    baseline_only_correct: int = Field(
        default=0, description="Discordant pairs where only the baseline is correct"
    )
    discordant_pairs: int = Field(default=0, description="Total discordant pairs (b + c)")
    p_value: float = Field(default=1.0, ge=0.0, le=1.0, description="Exact two-sided p-value")
    significant: bool = Field(default=False, description="p_value < 0.05")


class SealVerdict(_FrozenDTO):
    """Honest reading of the 70% accuracy seal: point estimate vs statistical support (IMP-0074)."""

    engine: str = "onnx"
    target: float = 0.70
    point_estimate: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    claimed: bool = Field(default=False, description="point_estimate >= target")
    statistically_supported: bool = Field(
        default=False, description="ci_low > target (95% confidence interval excludes it)"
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
    comparisons: list[PairedComparison] = Field(
        default_factory=list, description="Exact McNemar tests vs the majority baseline (IMP-0074)"
    )
    seal: SealVerdict | None = Field(
        default=None, description="70% accuracy seal verdict with uncertainty (IMP-0074)"
    )
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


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


class CalibrationReport(_FrozenDTO):
    """Probability calibration analysis of the System-One NLI (IMP-0095 / ADR-062)."""

    samples: int = Field(description="Number of (probability, label) pairs analysed")
    ece_raw: float = Field(description="Expected calibration error before calibration")
    ece_platt: float = Field(description="ECE after Platt scaling")
    ece_isotonic: float = Field(description="ECE after isotonic regression")
    brier_raw: float = Field(description="Brier score before calibration")
    brier_platt: float = Field(description="Brier score after Platt scaling")
    brier_isotonic: float = Field(description="Brier score after isotonic regression")
