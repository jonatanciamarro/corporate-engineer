"""Shift-Left TDD: orquestrador honesto, TDD real e loop limitado (Sprint 4 / IMP-0062).

Contratos cobertos (ADR-057):
- Gates fail-closed por padrao, com flag explicita e sem sobrepor advisor DENY;
- step_tdd exige RED observado antes de IMPLEMENT;
- dry_run/sem executor nunca reportam SUCCESS nem DELIVER fingido;
- retry AUDIT -> IMPLEMENT com teto de 3;
- execute_step despacha por estado real e ExecutionGraph executa um laco limitado.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from corporate_engineer.models import (
    GateAdvisoryReport,
    GatePhase,
    HumanGateAction,
    RunExecutionStatus,
    TaskInput,
    TestResult,
)
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph, ExecutionGraph


def _graph(
    tmp_path: Path, test_runner: Callable[[str], TestResult] | None = None
) -> AutonomousEngineeringGraph:
    task = TaskInput(
        ticket_id="IMP-0062-TEST",
        description="Harmonizar o orquestrador e o loop de execucao",
        workspace_path=str(tmp_path),
    )
    return AutonomousEngineeringGraph(task=task, test_runner=test_runner)


def _advisory(recommended: HumanGateAction = HumanGateAction.CONFIRM) -> GateAdvisoryReport:
    return GateAdvisoryReport(
        gate_phase=GatePhase.GATE_1,
        ticket_id="IMP-0062-TEST",
        recommended_action=recommended,
        physics_and_invariants="invariantes",
        boring_tech_check="baseline",
        decision_t0="decisao",
        pareto_summary="pareto",
        eval_and_redteam_plan="plano",
        human_prompt_summary="[GATE 1] Confirmar?",
    )


def _test_result(passed: bool, command: str = "pytest") -> TestResult:
    return TestResult(
        command=command,
        exit_code=0 if passed else 1,
        stdout="ok" if passed else "failed",
        stderr="",
        passed=passed,
    )


# --- Gates fail-closed ------------------------------------------------------


def test_gate_without_handler_denies_by_default(tmp_path: Path) -> None:
    graph = _graph(tmp_path)
    decision = graph._evaluate_gate_handler(_advisory(), None, [])

    assert decision.action == HumanGateAction.DENY
    assert decision.auto_approved is False
    assert decision.decided_by == "fail-closed-default"


def test_auto_approve_flag_is_explicit_and_recorded(tmp_path: Path) -> None:
    graph = _graph(tmp_path)
    warnings: list[str] = []
    decision = graph._evaluate_gate_handler(_advisory(), None, warnings, allow_auto_approve=True)

    assert decision.action == HumanGateAction.CONFIRM
    assert decision.auto_approved is True
    assert decision.decided_by == "auto-approved-flag"
    assert any("auto-approve" in warning.lower() for warning in warnings)
    assert graph.state.gate_history[-1] == decision


def test_auto_approve_never_overrides_advisor_deny(tmp_path: Path) -> None:
    graph = _graph(tmp_path)
    decision = graph._evaluate_gate_handler(
        _advisory(HumanGateAction.DENY), None, [], allow_auto_approve=True
    )

    assert decision.action == HumanGateAction.DENY
    assert decision.auto_approved is False


# --- TDD real ---------------------------------------------------------------


def test_step_tdd_requires_observed_red(tmp_path: Path) -> None:
    """A passing test before implementation is not RED: the phase must not advance."""
    graph = _graph(tmp_path)
    test_file = tmp_path / "test_x.py"
    test_file.write_text("def test_x():\n    assert True\n", encoding="utf-8")

    state = graph.step_tdd(str(test_file), run_test=lambda _: _test_result(True))

    assert state.phase == "TDD"
    assert state.error is not None and "RED" in state.error
    assert state.needs_human_approval is True
    assert state.test_results[-1].passed is True


def test_step_tdd_advances_after_real_red(tmp_path: Path) -> None:
    graph = _graph(tmp_path)
    test_file = tmp_path / "test_x.py"
    test_file.write_text("def test_x():\n    assert False\n", encoding="utf-8")

    state = graph.step_tdd(str(test_file), run_test=lambda _: _test_result(False))

    assert state.phase == "IMPLEMENT"
    assert state.error is None
    assert state.test_results[-1].passed is False


def test_step_tdd_dry_run_is_explicitly_simulated(tmp_path: Path) -> None:
    graph = _graph(tmp_path)

    state = graph.step_tdd("tests/test_x.py", dry_run=True)

    assert state.phase == "IMPLEMENT"
    assert state.test_results[-1].simulated is True
    assert state.test_results[-1].passed is False


def test_step_tdd_default_runner_executes_pytest(tmp_path: Path) -> None:
    """The real runner executes the target and observes the failing test."""
    graph = _graph(tmp_path)
    test_file = tmp_path / "test_real.py"
    test_file.write_text("def test_real():\n    assert 1 == 2\n", encoding="utf-8")

    state = graph.step_tdd(str(test_file))

    assert state.phase == "IMPLEMENT"
    assert state.test_results[-1].exit_code != 0
    assert "test_real" in state.test_results[-1].stdout


# --- Status honesto ---------------------------------------------------------


def test_dry_run_report_is_never_success_or_deliver(tmp_path: Path) -> None:
    graph = _graph(tmp_path)
    report = graph.run_pipeline(
        dry_run=True, strict_audit=False, auto_deliver=False, auto_approve_gates=True
    )

    assert report.status == RunExecutionStatus.DRY_RUN_SIMULATED
    assert report.final_phase != "DELIVER"
    assert report.is_simulated is True
    assert report.dry_run is True


def test_resolve_audit_outcome_bounds_retries() -> None:
    assert AutonomousEngineeringGraph._resolve_audit_outcome(True, 1) == ("DELIVER", None)
    assert AutonomousEngineeringGraph._resolve_audit_outcome(False, 1) == ("IMPLEMENT", None)
    assert AutonomousEngineeringGraph._resolve_audit_outcome(False, 3) == (
        "AUDIT",
        RunExecutionStatus.FAILED,
    )


# --- execute_step e ExecutionGraph ------------------------------------------


def test_execute_step_has_no_hardcoded_targets(tmp_path: Path) -> None:
    graph = _graph(tmp_path, test_runner=lambda _: _test_result(False))
    graph.step_plan("Plano", include_adversarial=True)
    graph.step_red_team()
    graph.step_transcend()
    graph.step_reverify(strict_adversarial=False)

    # TDD without a recorded test file must fail honestly instead of inventing one.
    state = graph.execute_step()
    assert state.phase == "TDD"
    assert state.error is not None and "test file" in state.error.lower()
    assert "tests/test_auto.py" not in state.test_files

    graph.state = state.model_copy(update={"test_files": ["tests/test_real.py"], "error": None})
    state = graph.execute_step()
    assert state.phase == "IMPLEMENT"

    # IMPLEMENT without an executor or pending diff must not fabricate code.
    state = graph.execute_step()
    assert state.phase == "IMPLEMENT"
    assert state.error is not None and "executor" in state.error.lower()


def test_execution_graph_runs_a_bounded_real_loop(tmp_path: Path) -> None:
    class _StubExecutionGraph(ExecutionGraph):
        def __init__(self, phases: list[str]) -> None:
            super().__init__(
                TaskInput(
                    ticket_id="STUB",
                    description="stub",
                    workspace_path=str(tmp_path),
                )
            )
            self._phases = phases
            self.calls = 0

        def execute_step(self):
            phase = self._phases[min(self.calls, len(self._phases) - 1)]
            self.calls += 1
            self.state = self.state.model_copy(update={"phase": phase})
            return self.state

    stub = _StubExecutionGraph(["TDD", "IMPLEMENT", "DELIVER"])
    history = stub.run_bounded(max_steps=10)

    assert [state.phase for state in history] == ["TDD", "IMPLEMENT", "DELIVER"]
    assert stub.calls == 3

    budget_stub = _StubExecutionGraph(["TDD"])
    assert len(budget_stub.run_bounded(max_steps=2)) == 2


# --- Contrato de DTO --------------------------------------------------------


def test_new_dto_defaults_are_backward_compatible() -> None:
    result = TestResult(command="pytest", exit_code=0, stdout="", stderr="", passed=True)
    assert result.simulated is False
    assert RunExecutionStatus("SUCCESS") == RunExecutionStatus.SUCCESS
    assert RunExecutionStatus.DRY_RUN_SIMULATED.value == "DRY_RUN_SIMULATED"
