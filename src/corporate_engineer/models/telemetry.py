"""Telemetry DTOs of corporate-engineer, re-exported by ``corporate_engineer.models``.

Split by domain for IMP-0072 / ADR-061; the package ``__init__`` preserves the full
historical import surface.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from corporate_engineer.models.base import _FrozenDTO

try:
    from datetime import UTC, datetime
except ImportError:
    from datetime import datetime, timezone

    UTC = timezone.utc  # noqa: UP017 # type: ignore[assignment]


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
