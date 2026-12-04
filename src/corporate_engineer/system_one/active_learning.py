"""
System-One Active Learning Recorder (IMP-0051 / ADR-045).
Captures low-confidence decisions (< floor) as JSONL samples outside git for future
retraining, with secret masking and best-effort I/O that never breaks the caller.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path

from corporate_engineer.models import (
    DEFAULT_ACTIVE_LEARNING_FLOOR,
    ActiveLearningReport,
    ActiveLearningSample,
)
from corporate_engineer.telemetry.fallback import emit_fallback_event

__all__ = [
    "ACTIVE_LEARNING_ENV_VAR",
    "DEFAULT_ACTIVE_LEARNING_FLOOR",
    "DEFAULT_CONFIDENCE_FLOOR",
    "DEFAULT_OUTPUT_SUBPATH",
    "SystemOneActiveLearningRecorder",
    "summarize_active_learning",
]

logger = logging.getLogger(__name__)

# Test/consumer-facing alias (IMP-0051 tests import this name).
DEFAULT_CONFIDENCE_FLOOR = DEFAULT_ACTIVE_LEARNING_FLOOR

ACTIVE_LEARNING_ENV_VAR = "CORP_S1_CONFIDENCE_FLOOR"
DEFAULT_OUTPUT_SUBPATH = Path("data") / "active_learning" / "low_confidence.jsonl"
_STATE_PREVIEW_LIMIT = 200


def _resolve_threshold(explicit: float | None) -> float:
    """Resolve the confidence floor from explicit arg, env var, or the 0.65 default."""
    if explicit is not None:
        return float(explicit)
    raw = os.environ.get(ACTIVE_LEARNING_ENV_VAR, "").strip()
    if raw:
        try:
            parsed = float(raw)
            if 0.0 <= parsed <= 1.0:
                return parsed
            logger.warning("%s must be within [0, 1] (got %r)", ACTIVE_LEARNING_ENV_VAR, raw)
        except ValueError:
            logger.warning("Invalid %s=%r; using default floor", ACTIVE_LEARNING_ENV_VAR, raw)
    return DEFAULT_ACTIVE_LEARNING_FLOOR


def _mask_state(state: str) -> str:
    """Truncate the decision state and redact it entirely when secrets are detected."""
    preview = " ".join(state.split())[:_STATE_PREVIEW_LIMIT]
    try:
        # Lazy import: quality/__init__ may be partially initialized during package boot.
        from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner

        scanner = CanonicalSecretScanner()
        if scanner.scan_text(preview, source_identifier="active_learning"):
            return "[REDACTED_SECRET]"
    except Exception:  # noqa: BLE001 - masking must never break recording
        return "[REDACTED_SECRET]"
    return preview


class SystemOneActiveLearningRecorder:
    """Persists low-confidence System-One decisions as JSONL (thread-safe, best-effort)."""

    _WRITE_LOCK = threading.Lock()

    def __init__(
        self,
        workspace_root: str | Path = ".",
        threshold: float | None = None,
        output_path: str | Path | None = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.threshold = _resolve_threshold(threshold)
        resolved_output = Path(output_path) if output_path else None
        self.output_path = (
            resolved_output.resolve()
            if resolved_output is not None and resolved_output.is_absolute()
            else (self.workspace_root / (resolved_output or DEFAULT_OUTPUT_SUBPATH)).resolve()
        )

    def record(
        self,
        decision_type: str,
        target: str,
        confidence: float,
        engine_name: str = "",
        state: str = "",
        fallback_reason: str | None = None,
    ) -> bool:
        """Persist the sample when confidence is below the floor; return whether written.

        Never raises: any I/O failure degrades to a structured fallback event so the
        decision path of the caller remains untouched.
        """
        try:
            confidence_value = float(confidence)
        except (TypeError, ValueError):
            return False
        if confidence_value >= self.threshold:
            return False

        sample = ActiveLearningSample(
            decision_type=decision_type,
            target=target,
            confidence=confidence_value,
            engine_name=engine_name,
            state_preview=_mask_state(state),
            fallback_reason=fallback_reason,
        )
        try:
            self.output_path.parent.mkdir(parents=True, exist_ok=True)
            line = json.dumps(sample.model_dump(), ensure_ascii=False)
            with self._WRITE_LOCK, self.output_path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
                handle.flush()
            return True
        except OSError as exc:
            emit_fallback_event(
                component="system_one.active_learning",
                primary="low_confidence_jsonl",
                fallback="drop-sample",
                reason=str(exc),
                action_required="Verify workspace write permissions for data/active_learning",
            )
            return False


def summarize_active_learning(path: str | Path) -> ActiveLearningReport:
    """Aggregate a low-confidence JSONL file into an ActiveLearningReport."""
    file_path = Path(path)
    by_engine: dict[str, int] = {}
    by_decision_type: dict[str, int] = {}
    total = 0
    below_floor = 0

    if file_path.is_file():
        for line in file_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            total += 1
            engine = str(payload.get("engine_name", "")) or "unknown"
            by_engine[engine] = by_engine.get(engine, 0) + 1
            decision_type = str(payload.get("decision_type", "")) or "unknown"
            by_decision_type[decision_type] = by_decision_type.get(decision_type, 0) + 1

    threshold = _resolve_threshold(None)
    if file_path.is_file():
        for line in file_path.read_text(encoding="utf-8").splitlines():
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            try:
                if float(payload.get("confidence", 1.0)) < threshold:
                    below_floor += 1
            except (TypeError, ValueError):
                continue

    return ActiveLearningReport(
        total_samples=total,
        by_engine=by_engine,
        by_decision_type=by_decision_type,
        below_floor_count=below_floor,
        threshold=threshold,
        output_path=str(file_path.resolve()) if file_path.exists() else str(file_path),
    )
