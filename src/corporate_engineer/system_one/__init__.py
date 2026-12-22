"""
System-One Decision Engine Module (IMP-0013).
Open-source, fast, and calibrated probabilistic decisions.
"""

from corporate_engineer.system_one.active_learning import (
    DEFAULT_ACTIVE_LEARNING_FLOOR as DEFAULT_CONFIDENCE_FLOOR,
)
from corporate_engineer.system_one.active_learning import (
    SystemOneActiveLearningRecorder,
    summarize_active_learning,
)
from corporate_engineer.system_one.base import SystemOneEngine
from corporate_engineer.system_one.benchmark import (
    SystemOneBenchmark,
    calculate_latency_stats,
)
from corporate_engineer.system_one.calibration import (
    apply_isotonic,
    apply_platt,
    brier_score,
    calibration_report,
    expected_calibration_error,
    fit_isotonic,
    fit_platt,
    load_calibration_pairs,
)
from corporate_engineer.system_one.dataset import SystemOneDatasetGenerator
from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
from corporate_engineer.system_one.nli_engine import (
    ONNXNLIDecisionEngine,
    clear_onnx_runtime_cache,
)
from corporate_engineer.system_one.outlines_engine import OutlinesDecisionEngine
from corporate_engineer.system_one.repo_extractor import RepoDatasetExtractor
from corporate_engineer.system_one.router import SystemOneRouter
from corporate_engineer.system_one.skill_router import SystemOneSkillRouter
from corporate_engineer.system_one.trainer import SystemOneTrainer

__all__ = [
    "DEFAULT_CONFIDENCE_FLOOR",
    "HeuristicDecisionEngine",
    "ONNXNLIDecisionEngine",
    "OutlinesDecisionEngine",
    "RepoDatasetExtractor",
    "SystemOneActiveLearningRecorder",
    "SystemOneBenchmark",
    "SystemOneDatasetGenerator",
    "SystemOneEngine",
    "SystemOneRouter",
    "SystemOneSkillRouter",
    "SystemOneTrainer",
    "apply_isotonic",
    "apply_platt",
    "brier_score",
    "calculate_latency_stats",
    "calibration_report",
    "clear_onnx_runtime_cache",
    "expected_calibration_error",
    "fit_isotonic",
    "fit_platt",
    "load_calibration_pairs",
    "summarize_active_learning",
]
