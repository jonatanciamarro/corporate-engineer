"""
Shift-Left TDD suite for IMP-0064 / ADR-054:
- `PhaseContractAuditor` executable contract for phase order and gate preconditions.
- `PhaseEventRecorder` ContextVar isolation and no-op outside capture.
- Live instrumentation of Phase 0 and both Gates.
- CLI `audit --phases`, MCP read-only `phase_contract`, exports and refiner mapping.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest
from pydantic import ValidationError

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def test_phase_contract_dtos_are_frozen() -> None:
    from corporate_engineer.models import (
        PhaseContractReport,
        PhaseContractStatus,
        PhaseEvent,
    )

    event = PhaseEvent(phase="PHASE_0", engine="refiner", sequence=1)
    with pytest.raises(ValidationError):
        event.engine = "mutated"  # type: ignore[misc]

    report = PhaseContractReport(passed=True, status=PhaseContractStatus.PASS)
    assert report.violations == []
    assert report.events_count == 0


def test_recorder_is_noop_outside_capture_and_sequences_inside() -> None:
    from corporate_engineer.quality.phase_contract import PhaseEventRecorder

    recorder = PhaseEventRecorder()
    assert recorder.record("PHASE_0", "refiner") is None

    with recorder.capture() as events:
        recorder.record("PHASE_0", "refiner")
        recorder.record("PHASE_0", "context")
        recorder.record("PHASE_0", "o-que-voce-faria")

    assert [e.sequence for e in events] == [1, 2, 3]
    assert [e.engine for e in events] == ["refiner", "context", "o-que-voce-faria"]
    assert recorder.active_events() == []


def test_auditor_passes_canonical_order_and_detects_inversion() -> None:
    from corporate_engineer.models import PhaseEvent
    from corporate_engineer.quality.phase_contract import PhaseContractAuditor

    auditor = PhaseContractAuditor(workspace_root=WORKSPACE_ROOT)
    canonical = [
        PhaseEvent(phase="PHASE_0", engine="refiner", sequence=1),
        PhaseEvent(phase="PHASE_0", engine="context", sequence=2),
        PhaseEvent(phase="PHASE_0", engine="o-que-voce-faria", sequence=3),
        PhaseEvent(phase="PHASE_0", engine="mentor", sequence=4),
    ]
    assert auditor.audit(canonical).passed is True

    inverted = [
        PhaseEvent(phase="PHASE_0", engine="context", sequence=1),
        PhaseEvent(phase="PHASE_0", engine="refiner", sequence=2),
    ]
    report = auditor.audit(inverted)
    assert report.passed is False
    assert any(v.rule_id == "P0-REF-CTX" for v in report.violations)


def test_auditor_requires_audit_before_gate2_advisory() -> None:
    from corporate_engineer.models import PhaseEvent
    from corporate_engineer.quality.phase_contract import PhaseContractAuditor

    auditor = PhaseContractAuditor(workspace_root=WORKSPACE_ROOT)
    missing_audit = [
        PhaseEvent(phase="GATE_2", engine="advisory", sequence=1),
        PhaseEvent(phase="GATE_2", engine="mentor", sequence=2),
    ]
    report = auditor.audit(missing_audit)
    assert report.passed is False
    assert any(v.rule_id == "G2-AUDIT-ADV" for v in report.violations)


def test_auditor_accepts_declared_phase0_advisor_skip_before_mentor() -> None:
    from corporate_engineer.models import PhaseEvent
    from corporate_engineer.quality.phase_contract import (
        ENGINE_CONTEXT,
        ENGINE_MENTOR,
        ENGINE_OQVF_SKIPPED,
        ENGINE_REFINER,
        PHASE_0,
        PhaseContractAuditor,
    )

    auditor = PhaseContractAuditor(workspace_root=WORKSPACE_ROOT)
    skipped = [
        PhaseEvent(phase=PHASE_0, engine=ENGINE_REFINER, sequence=1),
        PhaseEvent(phase=PHASE_0, engine=ENGINE_CONTEXT, sequence=2),
        PhaseEvent(phase=PHASE_0, engine=ENGINE_OQVF_SKIPPED, sequence=3),
        PhaseEvent(phase=PHASE_0, engine=ENGINE_MENTOR, sequence=4),
    ]

    report = auditor.audit(skipped)

    assert report.passed is True
    assert report.violations == []


def test_auditor_rejects_mentor_without_advisor_or_declared_skip() -> None:
    from corporate_engineer.models import PhaseEvent
    from corporate_engineer.quality.phase_contract import PhaseContractAuditor

    auditor = PhaseContractAuditor(workspace_root=WORKSPACE_ROOT)
    missing_advisor = [
        PhaseEvent(phase="PHASE_0", engine="refiner", sequence=1),
        PhaseEvent(phase="PHASE_0", engine="context", sequence=2),
        PhaseEvent(phase="PHASE_0", engine="mentor", sequence=3),
    ]

    report = auditor.audit(missing_advisor)

    assert report.passed is False
    assert any(v.rule_id == "P0-OQVF-MENTOR" for v in report.violations)


def test_auditor_rejects_skip_marker_after_mentor() -> None:
    from corporate_engineer.models import PhaseEvent
    from corporate_engineer.quality.phase_contract import PhaseContractAuditor

    auditor = PhaseContractAuditor(workspace_root=WORKSPACE_ROOT)
    late_skip = [
        PhaseEvent(phase="PHASE_0", engine="refiner", sequence=1),
        PhaseEvent(phase="PHASE_0", engine="context", sequence=2),
        PhaseEvent(phase="PHASE_0", engine="mentor", sequence=3),
        PhaseEvent(phase="PHASE_0", engine="o-que-voce-faria-skipped", sequence=4),
    ]

    report = auditor.audit(late_skip)

    assert report.passed is False
    assert any(v.rule_id == "P0-OQVF-MENTOR" for v in report.violations)


def test_low_risk_bypass_records_auditable_advisor_skip(tmp_path: Path) -> None:
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
    from corporate_engineer.quality.phase_contract import (
        ENGINE_MENTOR,
        ENGINE_OQVF,
        ENGINE_OQVF_SKIPPED,
        PhaseContractAuditor,
        PhaseEventRecorder,
    )

    recorder = PhaseEventRecorder()
    with recorder.capture() as events:
        plan = ProactiveAnticipator(workspace_path=tmp_path).anticipate("git status")

    engines = [event.engine for event in events if event.phase == "PHASE_0"]
    assert plan.risk_level == "LOW"
    assert plan.frontier_advisory is None
    assert ENGINE_OQVF not in engines
    assert ENGINE_OQVF_SKIPPED in engines
    assert engines.index(ENGINE_OQVF_SKIPPED) < engines.index(ENGINE_MENTOR)
    assert PhaseContractAuditor(workspace_root=tmp_path).audit(events).passed is True


def test_phase0_live_instrumentation_is_audited(tmp_path: Path) -> None:
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
    from corporate_engineer.quality.phase_contract import (
        PhaseContractAuditor,
        PhaseEventRecorder,
    )

    recorder = PhaseEventRecorder()
    with recorder.capture() as events:
        ProactiveAnticipator(workspace_path=tmp_path).anticipate(
            "Implementar circuit breaker no servidor MCP"
        )

    engines = [e.engine for e in events]
    assert "refiner" in engines
    assert "context" in engines
    assert "o-que-voce-faria" in engines
    assert "mentor" in engines
    assert PhaseContractAuditor(workspace_root=tmp_path).audit(events).passed is True


def test_full_pipeline_order_satisfies_gate_contracts(tmp_path: Path) -> None:
    from corporate_engineer.models import TaskInput
    from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph
    from corporate_engineer.quality.phase_contract import (
        PhaseContractAuditor,
        PhaseEventRecorder,
    )

    graph = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0064",
            description="Auditar contrato de fases",
            workspace_path=str(tmp_path),
            max_iterations=20,
        )
    )
    recorder = PhaseEventRecorder()
    with recorder.capture() as events:
        graph.run_pipeline(dry_run=True, strict_audit=False, auto_approve_gates=True)

    report = PhaseContractAuditor(workspace_root=tmp_path).audit(events)
    assert report.passed is True, [v.model_dump() for v in report.violations]
    engines = [(e.phase, e.engine) for e in events]
    assert ("GATE_1", "advisory") in engines
    assert ("GATE_1", "mentor") in engines
    assert ("GATE_2", "audit") in engines
    assert ("GATE_2", "advisory") in engines
    assert ("GATE_2", "mentor") in engines


def test_recorder_context_is_isolated_across_threads() -> None:
    from corporate_engineer.quality.phase_contract import PhaseEventRecorder

    recorder = PhaseEventRecorder()
    results: list[list[int]] = []
    lock = threading.Lock()

    def worker() -> None:
        with recorder.capture() as events:
            for index in range(10):
                recorder.record("PHASE_0", f"engine-{index}")
        with lock:
            results.append([e.sequence for e in events])

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(results) == 8
    assert all(seq == list(range(1, 11)) for seq in results)


def test_cli_audit_phases_flag_wires_the_auditor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from corporate_engineer.cli.main import main as cli_main
    from corporate_engineer.models import PhaseContractReport, PhaseContractStatus

    class FakeAuditor:
        def __init__(self, workspace_root: Path) -> None:
            self.workspace_root = workspace_root

        def run_full_probe(self) -> PhaseContractReport:
            return PhaseContractReport(passed=True, status=PhaseContractStatus.PASS)

    monkeypatch.setattr("corporate_engineer.cli.commands.quality.PhaseContractAuditor", FakeAuditor)
    rc = cli_main(["audit", "--phases", "--path", str(tmp_path), "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["phase_contract"]["passed"] is True


def test_mcp_server_exposes_read_only_phase_contract(tmp_path: Path) -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)
    tools = {t["name"]: t for t in server.list_tools()}
    assert "phase_contract" in tools
    assert "phase_contract" in server.get_capabilities().registered_tools

    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "phase_contract", "arguments": {}},
    }
    import io

    stdin_buf = io.StringIO(json.dumps(request) + "\n")
    stdout_buf = io.StringIO()
    assert server.serve(stdin=stdin_buf, stdout=stdout_buf) == 0
    response = json.loads(stdout_buf.getvalue().splitlines()[0])
    assert response["result"]["isError"] is False
    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload["passed"] is True


def test_exports_and_refiner_domain_mapping() -> None:
    import corporate_engineer.quality as quality_pkg
    from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner

    assert hasattr(quality_pkg, "PhaseContractAuditor")
    assert "PhaseContractAuditor" in quality_pkg.__all__
    assert (
        "src/corporate_engineer/quality/phase_contract.py"
        in ContextAwarePromptRefiner.DOMAIN_KEYWORDS["quality"]["modules"]
    )
