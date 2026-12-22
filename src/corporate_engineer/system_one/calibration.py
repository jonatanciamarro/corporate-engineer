"""
Probability calibration for the System-One NLI (IMP-0095 / ADR-062).

Pure-Python Platt scaling (logistic fit on the logit) and isotonic regression
(pool-adjacent-violators), with ECE/Brier before and after. Fitting happens on
validation data only; changing the live model semantics still needs approval.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from corporate_engineer.models import CalibrationReport

__all__ = [
    "apply_isotonic",
    "apply_platt",
    "brier_score",
    "calibration_report",
    "expected_calibration_error",
    "fit_isotonic",
    "fit_platt",
    "load_calibration_pairs",
]


def _clip(probability: float) -> float:
    return min(1.0 - 1e-6, max(1e-6, probability))


def fit_platt(
    probabilities: list[float],
    labels: list[int],
    iterations: int = 1000,
    learning_rate: float = 0.1,
) -> tuple[float, float]:
    """Fit Platt scaling ``sigmoid(a * logit(p) + b)`` by gradient descent on log-loss."""
    slope, intercept = 1.0, 0.0
    count = max(1, len(probabilities))
    for _ in range(iterations):
        grad_slope = 0.0
        grad_intercept = 0.0
        for probability, label in zip(probabilities, labels):
            clipped = _clip(probability)
            logit = math.log(clipped / (1 - clipped))
            prediction = 1.0 / (1.0 + math.exp(-(slope * logit + intercept)))
            error = prediction - label
            grad_slope += error * logit
            grad_intercept += error
        slope -= learning_rate * grad_slope / count
        intercept -= learning_rate * grad_intercept / count
    return slope, intercept


def apply_platt(probability: float, slope: float, intercept: float) -> float:
    """Apply a fitted Platt calibration to one probability."""
    clipped = _clip(probability)
    logit = math.log(clipped / (1 - clipped))
    return 1.0 / (1.0 + math.exp(-(slope * logit + intercept)))


def fit_isotonic(probabilities: list[float], labels: list[int]) -> list[tuple[float, float]]:
    """Fit isotonic regression (PAVA) and return ``(max_prob, calibrated)`` blocks."""
    blocks: list[list[float]] = []
    for probability, label in sorted(zip(probabilities, labels)):
        blocks.append([probability, float(label), 1.0])
        while len(blocks) >= 2 and blocks[-2][1] / blocks[-2][2] > blocks[-1][1] / blocks[-1][2]:
            last = blocks.pop()
            blocks[-1][0] = max(blocks[-1][0], last[0])
            blocks[-1][1] += last[1]
            blocks[-1][2] += last[2]
    return [(block[0], block[1] / block[2]) for block in blocks]


def apply_isotonic(probability: float, knots: list[tuple[float, float]]) -> float:
    """Apply fitted isotonic blocks to one probability."""
    for max_prob, calibrated in knots:
        if probability <= max_prob:
            return calibrated
    return knots[-1][1] if knots else probability


def expected_calibration_error(
    probabilities: list[float], labels: list[int], bins: int = 10
) -> float:
    """ECE over equal-width confidence bins."""
    if not probabilities:
        return 0.0
    buckets: list[list[tuple[float, int]]] = [[] for _ in range(bins)]
    for probability, label in zip(probabilities, labels):
        buckets[min(bins - 1, int(probability * bins))].append((probability, label))
    total = len(probabilities)
    error = 0.0
    for bucket in buckets:
        if not bucket:
            continue
        avg_confidence = sum(p for p, _ in bucket) / len(bucket)
        avg_accuracy = sum(y for _, y in bucket) / len(bucket)
        error += abs(avg_confidence - avg_accuracy) * len(bucket) / total
    return error


def brier_score(probabilities: list[float], labels: list[int]) -> float:
    """Mean squared error between probabilities and binary labels."""
    if not probabilities:
        return 0.0
    return sum((p - y) ** 2 for p, y in zip(probabilities, labels)) / len(probabilities)


def calibration_report(probabilities: list[float], labels: list[int]) -> CalibrationReport:
    """Fit both calibrators and report ECE/Brier before and after (validation data only)."""
    slope, intercept = fit_platt(probabilities, labels)
    platt = [apply_platt(p, slope, intercept) for p in probabilities]
    knots = fit_isotonic(probabilities, labels)
    isotonic = [apply_isotonic(p, knots) for p in probabilities]
    return CalibrationReport(
        samples=len(probabilities),
        ece_raw=expected_calibration_error(probabilities, labels),
        ece_platt=expected_calibration_error(platt, labels),
        ece_isotonic=expected_calibration_error(isotonic, labels),
        brier_raw=brier_score(probabilities, labels),
        brier_platt=brier_score(platt, labels),
        brier_isotonic=brier_score(isotonic, labels),
    )


def load_calibration_pairs(path: str | Path) -> tuple[list[float], list[int]]:
    """Load ``{"prob": p, "label": 0|1}`` JSONL pairs from disk."""
    probabilities: list[float] = []
    labels: list[int] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        probabilities.append(float(payload["prob"]))
        labels.append(1 if int(payload["label"]) else 0)
    return probabilities, labels
