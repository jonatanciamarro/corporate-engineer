"""
Evaluation-Driven Development (EDD) module for Corporate Autonomous Engineer.
"""

from corporate_engineer.eval.holdout import (
    EVAL_HOLDOUT_SPLIT_SUBPATH,
    persist_eval_report,
    run_default_evaluation,
    run_holdout_evaluation,
)
from corporate_engineer.eval.scorecard import SemanticCodeEvaluator
from corporate_engineer.models import EvaluationAxisScore, SemanticEvaluationReport

__all__ = [
    "EVAL_HOLDOUT_SPLIT_SUBPATH",
    "EvaluationAxisScore",
    "SemanticCodeEvaluator",
    "SemanticEvaluationReport",
    "persist_eval_report",
    "run_default_evaluation",
    "run_holdout_evaluation",
]
