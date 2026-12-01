"""
OpenTelemetry Telemetry module for Corporate Autonomous Engineer.
"""

from corporate_engineer.models import AgentSpan, FallbackEvent, TraceReport
from corporate_engineer.telemetry.fallback import (
    capture_fallback_events,
    clear_fallback_events,
    emit_fallback_event,
    format_fallback_tag,
    format_fallback_warnings,
    get_recent_fallback_events,
)
from corporate_engineer.telemetry.tracer import AgentTracer

__all__ = [
    "AgentSpan",
    "AgentTracer",
    "FallbackEvent",
    "TraceReport",
    "capture_fallback_events",
    "clear_fallback_events",
    "emit_fallback_event",
    "format_fallback_tag",
    "format_fallback_warnings",
    "get_recent_fallback_events",
]
