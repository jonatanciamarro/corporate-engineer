"""
Central Fallback Telemetry Layer (IMP-0047 / ADR-040).
Emits structured JSON events exclusively to stderr whenever any subsystem degrades
to a fallback, ensuring zero silent fallbacks without corrupting stdout JSON/JSON-RPC.
"""

from __future__ import annotations

import contextvars
import logging
import os
import sys
import threading
from collections import deque
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from corporate_engineer.models import FallbackEvent

_DLL_LOCK = threading.RLock()
_REGISTERED_DLL_DIRS: set[str] = set()
_DLL_COOKIES: list[Any] = []


def register_windows_dll_directories() -> list[str]:
    """Idempotently register Python/venv DLL search directories on Windows."""
    if os.name != "nt" or not hasattr(os, "add_dll_directory"):
        return []

    candidates = (
        Path(sys.prefix),
        Path(sys.prefix) / "Scripts",
        Path(sys.prefix) / "Library" / "bin",
        Path(sys.base_prefix),
    )
    newly_added: list[str] = []
    with _DLL_LOCK:
        for candidate in candidates:
            if not candidate.is_dir():
                continue
            resolved = str(candidate.resolve())
            if resolved in _REGISTERED_DLL_DIRS:
                continue
            try:
                cookie = os.add_dll_directory(resolved)
                _DLL_COOKIES.append(cookie)
                _REGISTERED_DLL_DIRS.add(resolved)
                newly_added.append(resolved)
            except OSError:
                continue
    return newly_added


_FALLBACK_LOGGER_NAME = "corporate_engineer.fallback"
_BUFFER_LOCK = threading.RLock()
_EVENT_BUFFER: deque[FallbackEvent] = deque(maxlen=200)
_ACTIVE_COLLECTOR: contextvars.ContextVar[list[FallbackEvent] | None] = contextvars.ContextVar(
    "corporate_engineer_fallback_collector",
    default=None,
)


class _DynamicStderrHandler(logging.Handler):
    """Write formatted log records to the active sys.stderr so captures always see them."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            stream = sys.stderr
            if stream is not None:
                stream.write(msg + "\n")
                stream.flush()
        except Exception:  # noqa: BLE001
            self.handleError(record)


def _get_fallback_logger() -> logging.Logger:
    """Return the dedicated stderr-only JSON logger for fallback events."""
    fallback_logger = logging.getLogger(_FALLBACK_LOGGER_NAME)
    fallback_logger.setLevel(logging.WARNING)
    fallback_logger.propagate = False
    if not any(isinstance(h, _DynamicStderrHandler) for h in fallback_logger.handlers):
        handler = _DynamicStderrHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        fallback_logger.addHandler(handler)
    # IMP-0145: fallback payloads pass through the redacting filter so secrets/PII
    # never reach stderr captures in clear text. Imported lazily to avoid a cycle
    # (quality.data_governance does not depend on telemetry).
    try:
        from corporate_engineer.quality.data_governance import RedactingLogFilter

        if not any(isinstance(f, RedactingLogFilter) for f in fallback_logger.filters):
            fallback_logger.addFilter(RedactingLogFilter())
    except (ImportError, OSError, RuntimeError):
        pass
    return fallback_logger


def emit_fallback_event(
    *,
    component: str,
    primary: str,
    fallback: str,
    reason: str,
    action_required: str = "",
) -> FallbackEvent:
    """Emit a structured JSON fallback event to stderr and record it in active buffers."""
    event = FallbackEvent(
        component=component,
        primary=primary,
        fallback=fallback,
        reason=reason,
        action_required=action_required,
    )
    _get_fallback_logger().warning(event.model_dump_json())

    with _BUFFER_LOCK:
        _EVENT_BUFFER.append(event)

    collector = _ACTIVE_COLLECTOR.get()
    if collector is not None:
        collector.append(event)

    return event


@contextmanager
def capture_fallback_events() -> Generator[list[FallbackEvent], None, None]:
    """Capture fallback events emitted inside the current execution context."""
    local_events: list[FallbackEvent] = []
    token = _ACTIVE_COLLECTOR.set(local_events)
    try:
        yield local_events
    finally:
        _ACTIVE_COLLECTOR.reset(token)


def get_recent_fallback_events(limit: int = 20) -> list[FallbackEvent]:
    """Return the most recent fallback events recorded in this process."""
    if limit <= 0:
        return []
    with _BUFFER_LOCK:
        return list(_EVENT_BUFFER)[-limit:]


def clear_fallback_events() -> None:
    """Clear the process-wide fallback event ring buffer."""
    with _BUFFER_LOCK:
        _EVENT_BUFFER.clear()


def format_fallback_warnings(events: Sequence[FallbackEvent]) -> list[str]:
    """Deduplicate and format fallback events into human-readable warning lines."""
    warnings: list[str] = []
    seen: set[tuple[str, str, str]] = set()
    for ev in events:
        key = (ev.component, ev.fallback, ev.reason)
        if key in seen:
            continue
        seen.add(key)
        suffix = f" | Ação: {ev.action_required}" if ev.action_required else ""
        warnings.append(
            f"[FALLBACK:{ev.component}:{ev.primary}->{ev.fallback}] {ev.reason}{suffix}"
        )
    return warnings


def format_fallback_tag(events: Sequence[FallbackEvent]) -> str:
    """Build a compact single-token fallback tag for length-constrained hooks."""
    if not events:
        return ""
    components = list(dict.fromkeys(ev.component.split(".")[-1] for ev in events))
    return f"FALLBACK:{','.join(components[:2])}"
