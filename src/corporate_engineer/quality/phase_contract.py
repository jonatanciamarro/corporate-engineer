"""
Executable phase-order contract, runtime event recorder and auditor (IMP-0064 / ADR-054).

The recorder is context-scoped: it is a no-op unless a `capture()` block is active, so
production code pays only a ContextVar lookup. The auditor compares the recorded
`(phase, engine)` sequence against declarative `PHASE_CONTRACTS`, turning prose
invariants (e.g. "Gate 2 advisory only after audit") into a failing check.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from corporate_engineer.models import (
    PhaseContractReport,
    PhaseContractStatus,
    PhaseContractViolation,
    PhaseEvent,
    PhaseOrderRule,
)

__all__ = ["PhaseContractAuditor", "PhaseEventRecorder"]

PHASE_0 = "PHASE_0"
GATE_1 = "GATE_1"
GATE_2 = "GATE_2"

ENGINE_REFINER = "refiner"
ENGINE_CONTEXT = "context"
ENGINE_OQVF = "o-que-voce-faria"
ENGINE_OQVF_SKIPPED = "o-que-voce-faria-skipped"
ENGINE_MENTOR = "mentor"
ENGINE_ADVISORY = "advisory"
ENGINE_AUDIT = "audit"

_ACTIVE_EVENTS: ContextVar[list[PhaseEvent] | None] = ContextVar(
    "corporate_engineer_phase_events", default=None
)
_EVENT_LOCK = threading.RLock()


class PhaseEventRecorder:
    """Context-scoped, thread-safe recorder of phase/engine execution events."""

    @contextmanager
    def capture(self) -> Iterator[list[PhaseEvent]]:
        """Activate recording for the current context and yield the backing event list."""
        parent = _ACTIVE_EVENTS.get()
        if parent is not None:
            yield parent
            return
        events: list[PhaseEvent] = []
        token = _ACTIVE_EVENTS.set(events)
        try:
            yield events
        finally:
            _ACTIVE_EVENTS.reset(token)

    @classmethod
    def record(cls, phase: str, engine: str) -> PhaseEvent | None:
        """Append an event when recording is active; otherwise return None (no-op)."""
        events = _ACTIVE_EVENTS.get()
        if events is None:
            return None
        with _EVENT_LOCK:
            event = PhaseEvent(phase=phase, engine=engine, sequence=len(events) + 1)
            events.append(event)
        return event

    @staticmethod
    def active_events() -> list[PhaseEvent]:
        """Return a snapshot of the events recorded in the current context."""
        return list(_ACTIVE_EVENTS.get() or ())


class PhaseContractAuditor:
    """Audit recorded pipeline events against the executable phase contract."""

    PHASE_CONTRACTS: tuple[PhaseOrderRule, ...] = (
        PhaseOrderRule(
            rule_id="P0-REF-CTX",
            phase=PHASE_0,
            before=ENGINE_REFINER,
            after=ENGINE_CONTEXT,
            description="Context injection must happen after the user input is refined.",
        ),
        PhaseOrderRule(
            rule_id="P0-CTX-OQVF",
            phase=PHASE_0,
            before=ENGINE_CONTEXT,
            after=ENGINE_OQVF,
            description="o-que-voce-faria must judge the already-injected context.",
        ),
        PhaseOrderRule(
            rule_id="P0-OQVF-MENTOR",
            phase=PHASE_0,
            before=ENGINE_OQVF,
            after=ENGINE_MENTOR,
            description="The mentor must teach the decision already issued by the advisor.",
            skip_marker=ENGINE_OQVF_SKIPPED,
        ),
        PhaseOrderRule(
            rule_id="G1-ADV-MENTOR",
            phase=GATE_1,
            before=ENGINE_ADVISORY,
            after=ENGINE_MENTOR,
            description="Gate 1 mentor attaches after the frontier advisory.",
        ),
        PhaseOrderRule(
            rule_id="G2-AUDIT-ADV",
            phase=GATE_2,
            before=ENGINE_AUDIT,
            after=ENGINE_ADVISORY,
            description="Gate 2 must never be advised before the audit result exists.",
        ),
        PhaseOrderRule(
            rule_id="G2-ADV-MENTOR",
            phase=GATE_2,
            before=ENGINE_ADVISORY,
            after=ENGINE_MENTOR,
            description="Gate 2 mentor attaches after the frontier advisory.",
        ),
    )

    def __init__(self, workspace_root: str | Path = ".") -> None:
        self.workspace_root = Path(workspace_root).resolve()

    def audit(self, events: list[PhaseEvent]) -> PhaseContractReport:
        """Evaluate ordering and precondition rules over a recorded event stream."""
        grouped: dict[str, list[str]] = {}
        for event in sorted(events, key=lambda item: item.sequence):
            grouped.setdefault(event.phase.upper(), []).append(event.engine)

        violations: list[PhaseContractViolation] = []
        for rule in self.PHASE_CONTRACTS:
            observed = grouped.get(rule.phase, [])
            if rule.after not in observed:
                continue
            if rule.before in observed:
                if observed.index(rule.before) > observed.index(rule.after):
                    violations.append(
                        PhaseContractViolation(
                            rule_id=rule.rule_id,
                            phase=rule.phase,
                            expected=f"{rule.before} antes de {rule.after}",
                            observed=" -> ".join(observed),
                            detail=rule.description,
                        )
                    )
            elif rule.skip_marker is not None and rule.skip_marker in observed:
                if observed.index(rule.skip_marker) > observed.index(rule.after):
                    violations.append(
                        PhaseContractViolation(
                            rule_id=rule.rule_id,
                            phase=rule.phase,
                            expected=f"{rule.skip_marker} antes de {rule.after}",
                            observed=" -> ".join(observed),
                            detail=rule.description,
                        )
                    )
            else:
                violations.append(
                    PhaseContractViolation(
                        rule_id=rule.rule_id,
                        phase=rule.phase,
                        expected=f"{rule.before} antes de {rule.after}",
                        observed=f"{rule.after} sem {rule.before}",
                        detail=rule.description,
                    )
                )

        return PhaseContractReport(
            passed=not violations,
            status=PhaseContractStatus.PASS if not violations else PhaseContractStatus.VIOLATION,
            violations=violations,
            events_count=len(events),
            rules_checked=len(self.PHASE_CONTRACTS),
        )

    def run_gate_probe(self) -> PhaseContractReport:
        """Exercise both gates (read-only) and audit the recorded order."""
        from corporate_engineer.models import TaskInput
        from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph

        graph = AutonomousEngineeringGraph(
            task=TaskInput(
                ticket_id="PHASE-CONTRACT",
                description="Phase contract gate probe",
                workspace_path=str(self.workspace_root),
            )
        )
        with PhaseEventRecorder().capture() as events:
            graph.step_gate_1(topic="Contrato de fases", risk_level="MEDIUM")
            PhaseEventRecorder.record(GATE_2, ENGINE_AUDIT)
            graph.step_gate_2(topic="Contrato de fases", risk_level="MEDIUM", audit_passed=True)
        return self.audit(events)

    def run_full_probe(self) -> PhaseContractReport:
        """Exercise Phase 0 and both gates (no checkpoints) and audit the full order."""
        from corporate_engineer.models import TaskInput
        from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
        from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph

        graph = AutonomousEngineeringGraph(
            task=TaskInput(
                ticket_id="PHASE-CONTRACT",
                description="Phase contract full probe",
                workspace_path=str(self.workspace_root),
            )
        )
        with PhaseEventRecorder().capture() as events:
            ProactiveAnticipator(workspace_path=self.workspace_root).anticipate(
                "Implementar circuit breaker no servidor MCP"
            )
            graph.step_gate_1(topic="Contrato de fases", risk_level="MEDIUM")
            PhaseEventRecorder.record(GATE_2, ENGINE_AUDIT)
            graph.step_gate_2(topic="Contrato de fases", risk_level="MEDIUM", audit_passed=True)
        return self.audit(events)
