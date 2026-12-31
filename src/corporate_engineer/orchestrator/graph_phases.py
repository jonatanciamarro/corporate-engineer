"""
Phase executors extracted from ``AutonomousEngineeringGraph.run_pipeline``
(IMP-0070 / ADR-061).

Each executor preserves the exact side-effect order of the original monolithic
loop (checkpoint creation, ``AgentState`` copies, warnings, early returns) while
keeping ``run_pipeline`` within its structural budget. The graph keeps the FSM
orchestration; this module owns the per-phase body.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, NamedTuple

from corporate_engineer.models import (
    CodeDiff,
    DialecticalLoopResult,
    GateAdvisoryReport,
    GateHumanDecision,
    HardeningProbe,
    HumanGateAction,
    RevisedPromptSpec,
    RunExecutionReport,
    RunExecutionStatus,
)
from corporate_engineer.quality.gate import DEFAULT_FULL_SUITE_TIMEOUT_SECONDS, resolve_test_timeout
from corporate_engineer.quality.phase_contract import (
    ENGINE_AUDIT,
    GATE_2,
    PhaseEventRecorder,
)

if TYPE_CHECKING:
    from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph


class GatePhaseOutcome(NamedTuple):
    """Control-flow result of a human gate phase (IMP-0070).

    ``terminal_report`` ends the pipeline; ``reprompt_prompt`` asks the caller
    to continue the main loop with a (possibly empty) replacement prompt.
    """

    terminal_report: RunExecutionReport | None = None
    reprompt_prompt: str | None = None


class PlanningPhaseOutcome(NamedTuple):
    """Result of the planning + adversarial dialectic phase (IMP-0070)."""

    anticipation_plan: Any
    spec: RevisedPromptSpec
    dialectical_result: DialecticalLoopResult
    terminal_report: RunExecutionReport | None = None


class AuditLoopOutcome(NamedTuple):
    """Result of the implement/audit retry loop (IMP-0070)."""

    terminal_report: RunExecutionReport | None = None
    audit_passed: bool = False
    secret_ok: bool = False
    wiring_ok: bool = False


class LoopOutcome(NamedTuple):
    """Result of the phase orchestration loop (IMP-0070)."""

    current_prompt: str
    terminal_report: RunExecutionReport | None = None


def advance_gate_reprompt(
    new_prompt: str, reprompt_count: int, current_prompt: str
) -> tuple[int, str]:
    """Apply one Gate reprompt: bump the shared counter and swap the prompt when given."""
    stripped = new_prompt.strip()
    return reprompt_count + 1, stripped or current_prompt


class PipelinePhaseExecutor:
    """Executes individual Corp-Pipeline phases on behalf of the graph (IMP-0070)."""

    def __init__(self, graph: AutonomousEngineeringGraph) -> None:
        self.graph = graph

    # -- Phase 2: Shift-Left TDD ------------------------------------------

    def run_tdd_phase(
        self,
        spec: RevisedPromptSpec,
        *,
        dry_run: bool,
        details: dict[str, Any],
    ) -> str:
        """Run the surgical TDD phase and return the created checkpoint name."""
        from corporate_engineer.quality.surgical_runner import SurgicalTestRunner

        graph = self.graph
        surgical_runner = SurgicalTestRunner(root_path=graph.workspace_path)
        changed_files = surgical_runner.collect_changed_files()
        affected_tests = surgical_runner.resolve_affected_tests(changed_files)
        details["surgical_test"] = {
            "changed_files": changed_files,
            "affected_tests": affected_tests,
        }

        if affected_tests:
            test_target = affected_tests[0]
        elif spec.tdd_test_scenarios:
            test_target = spec.tdd_test_scenarios[0]
        else:
            test_target = f"tests/test_{graph.task.ticket_id.lower().replace('-', '_')}.py"

        graph.step_tdd(test_target, dry_run=dry_run)
        if affected_tests:
            merged_tests = list(dict.fromkeys([*graph.state.test_files, *affected_tests]))
            graph.state = graph.state.model_copy(update={"test_files": merged_tests})
        return graph.save_checkpoint().name

    # -- Phase 1 -> 1.7: planning & adversarial dialectic -------------------

    def run_planning_dialectic_phase(
        self,
        *,
        current_prompt: str,
        anticipator: Any,
        strict_audit: bool,
        details: dict[str, Any],
        checkpoints_created: list[str],
        warnings: list[str],
        is_simulated: bool,
        dry_run: bool,
        t0: float,
    ) -> PlanningPhaseOutcome:
        """Run Phase 1 planning plus the 1.5/1.6/1.7 adversarial loop (checkpoints included)."""
        from corporate_engineer.models import TranscendencePlan
        from corporate_engineer.orchestrator.adversarial import AdversarialLoopCoordinator
        from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator

        graph = self.graph
        if (
            type(anticipator).anticipate is not ProactiveAnticipator.anticipate
            or "anticipate" in anticipator.__dict__
        ):
            anticipation_plan = anticipator.anticipate(current_prompt)
            spec = anticipator.refiner.refine(current_prompt, bypass_gate=False)
        else:
            anticipation_plan, spec = anticipator.anticipate_with_spec(current_prompt)
            if spec.is_bypassed:
                spec = anticipator.refiner.refine(current_prompt, bypass_gate=False)

        plan_dict = anticipation_plan.model_dump()
        plan_dict["step_1"] = plan_dict.get("step_immediate_1")
        plan_dict["step_2"] = plan_dict.get("step_subsequent_2")
        details["anticipation_plan"] = plan_dict

        plan_text = (
            anticipation_plan.structured_metaprompt
            if anticipation_plan.structured_metaprompt
            else (
                spec.metaprompt
                if spec.metaprompt
                else f"Plano de Engenharia para {graph.task.ticket_id}"
            )
        )

        graph.step_plan(plan_text, include_adversarial=True)
        checkpoints_created.append(graph.save_checkpoint().name)

        dialectical_coord = AdversarialLoopCoordinator()
        dialectical_res = dialectical_coord.run_dialectical_loop(
            plan_id=graph.task.ticket_id,
            plan_text=plan_text,
            risk_level=getattr(anticipation_plan, "risk_level", "MEDIUM"),
        )
        graph.step_red_team(attack_report=dialectical_res.initial_attack)
        checkpoints_created.append(graph.save_checkpoint().name)

        baseline_transcendence = dialectical_res.transcendence or TranscendencePlan(
            plan_id=graph.task.ticket_id,
            transcended_architecture=(
                "Fast-Path Bypass: Arquitetura validada sem vulnerabilidades crÃ­ticas."
            ),
            structural_invariants=[],
            residual_risk="LOW",
        )
        graph.step_transcend(transcendence_plan=baseline_transcendence)
        checkpoints_created.append(graph.save_checkpoint().name)

        graph.step_reverify(dialectical_result=dialectical_res, strict_adversarial=strict_audit)
        checkpoints_created.append(graph.save_checkpoint().name)

        details["adversarial_verdict"] = dialectical_res.verdict.status.value
        details["chaos_matrix"] = [c.model_dump() for c in dialectical_res.verdict.chaos_matrix]
        details["chaos_tdd_scenarios"] = [
            c.tdd_scenario for c in dialectical_res.verdict.chaos_matrix
        ]
        details["dialectical_result"] = dialectical_res.model_dump()
        details["phase_history"] = list(graph.state.phase_history)

        terminal: RunExecutionReport | None = None
        if graph.state.phase == "REVERIFY":
            warnings.append(
                graph.state.error
                or "Adversarial Phase 1.7 blocked TDD (HARDEN_REQUIRED under strict_audit)."
            )
            terminal = RunExecutionReport(
                ticket_id=graph.task.ticket_id,
                task_description=current_prompt,
                status=RunExecutionStatus.AUDIT_FAILED,
                final_phase=graph.state.phase,
                iterations=graph.state.iteration_count,
                checkpoints_created=checkpoints_created,
                refined_plan=graph.state.plan,
                test_files=graph.state.test_files,
                code_changes_count=len(graph.state.code_changes),
                audit_passed=False,
                is_simulated=is_simulated,
                warnings=warnings,
                duration_seconds=round(time.perf_counter() - t0, 4),
                dry_run=dry_run,
                details=details,
            )
        return PlanningPhaseOutcome(
            anticipation_plan=anticipation_plan,
            spec=spec,
            dialectical_result=dialectical_res,
            terminal_report=terminal,
        )

    # -- Gate 2 -----------------------------------------------------------

    def run_gate_2_phase(
        self,
        *,
        current_prompt: str,
        anticipation_plan: Any,
        audit_passed: bool,
        secret_ok: bool,
        wiring_ok: bool,
        gate_handler: Callable[[GateAdvisoryReport], GateHumanDecision] | None,
        auto_approve_gates: bool,
        max_reprompts: int,
        reprompt_count: int,
        warnings: list[str],
        details: dict[str, Any],
        checkpoints_created: list[str],
        is_simulated: bool,
        dry_run: bool,
        t0: float,
    ) -> GatePhaseOutcome:
        """Run Gate 2 advisory + human decision, mirroring the original control flow."""
        graph = self.graph
        g2_advisory = graph.step_gate_2(
            topic=current_prompt,
            audit_passed=audit_passed,
            risk_level=getattr(anticipation_plan, "risk_level", "MEDIUM"),
            target_files=list(anticipation_plan.blast_radius_estimate),
            secret_scan_passed=secret_ok,
            wiring_passed=wiring_ok,
        )
        details["gate_2_advisory"] = g2_advisory.model_dump()
        g2_decision = graph._evaluate_gate_handler(
            g2_advisory,
            gate_handler,
            warnings,
            allow_auto_approve=auto_approve_gates,
        )
        details["gate_history"] = [decision.model_dump() for decision in graph.state.gate_history]

        if g2_decision.action == HumanGateAction.DENY:
            graph.state = graph.state.model_copy(
                update={
                    "phase": "GATE_2",
                    "needs_human_approval": True,
                    "error": g2_decision.rationale or "Denied at Gate 2.",
                }
            )
            cp_g2 = graph.save_checkpoint()
            checkpoints_created.append(cp_g2.name)
            return GatePhaseOutcome(
                terminal_report=RunExecutionReport(
                    ticket_id=graph.task.ticket_id,
                    task_description=current_prompt,
                    status=RunExecutionStatus.GATE_2_DENIED,
                    final_phase="GATE_2",
                    iterations=graph.state.iteration_count,
                    checkpoints_created=checkpoints_created,
                    refined_plan=graph.state.plan,
                    test_files=graph.state.test_files,
                    code_changes_count=len(graph.state.code_changes),
                    audit_passed=False,
                    is_simulated=is_simulated,
                    warnings=warnings,
                    duration_seconds=round(time.perf_counter() - t0, 4),
                    dry_run=dry_run,
                    details=details,
                )
            )

        if g2_decision.action == HumanGateAction.REPROMPT:
            if reprompt_count >= max_reprompts:
                graph.state = graph.state.model_copy(
                    update={
                        "phase": "GATE_2",
                        "needs_human_approval": True,
                        "error": f"Gate 2 reprompt limit ({max_reprompts}) exceeded.",
                    }
                )
                return GatePhaseOutcome(
                    terminal_report=RunExecutionReport(
                        ticket_id=graph.task.ticket_id,
                        task_description=current_prompt,
                        status=RunExecutionStatus.GATE_REPROMPT_LIMIT,
                        final_phase="GATE_2",
                        iterations=graph.state.iteration_count,
                        checkpoints_created=checkpoints_created,
                        refined_plan=graph.state.plan,
                        test_files=graph.state.test_files,
                        code_changes_count=len(graph.state.code_changes),
                        audit_passed=False,
                        is_simulated=is_simulated,
                        warnings=warnings,
                        duration_seconds=round(time.perf_counter() - t0, 4),
                        dry_run=dry_run,
                        details=details,
                    )
                )
            return GatePhaseOutcome(reprompt_prompt=g2_decision.new_prompt)

        return GatePhaseOutcome()

    # -- Gate 1 -----------------------------------------------------------

    def run_gate_1_phase(
        self,
        *,
        current_prompt: str,
        anticipation_plan: Any,
        adversarial_verdict: Any,
        gate_handler: Callable[[GateAdvisoryReport], GateHumanDecision] | None,
        auto_approve_gates: bool,
        max_reprompts: int,
        reprompt_count: int,
        warnings: list[str],
        details: dict[str, Any],
        checkpoints_created: list[str],
        is_simulated: bool,
        dry_run: bool,
        t0: float,
    ) -> GatePhaseOutcome:
        """Run Gate 1 advisory + human decision, mirroring the original control flow."""
        graph = self.graph
        g1_advisory = graph.step_gate_1(
            topic=current_prompt,
            risk_level=getattr(anticipation_plan, "risk_level", "MEDIUM"),
            target_files=list(anticipation_plan.blast_radius_estimate),
            adversarial_verdict=adversarial_verdict,
        )
        details["gate_1_advisory"] = g1_advisory.model_dump()
        g1_decision = graph._evaluate_gate_handler(
            g1_advisory,
            gate_handler,
            warnings,
            allow_auto_approve=auto_approve_gates,
        )
        details["gate_history"] = [decision.model_dump() for decision in graph.state.gate_history]

        if g1_decision.action == HumanGateAction.DENY:
            graph.state = graph.state.model_copy(
                update={
                    "phase": "GATE_1",
                    "needs_human_approval": True,
                    "error": g1_decision.rationale or "Denied at Gate 1.",
                }
            )
            cp_g1 = graph.save_checkpoint()
            checkpoints_created.append(cp_g1.name)
            return GatePhaseOutcome(
                terminal_report=RunExecutionReport(
                    ticket_id=graph.task.ticket_id,
                    task_description=current_prompt,
                    status=RunExecutionStatus.GATE_1_DENIED,
                    final_phase="GATE_1",
                    iterations=graph.state.iteration_count,
                    checkpoints_created=checkpoints_created,
                    refined_plan=graph.state.plan,
                    test_files=graph.state.test_files,
                    code_changes_count=len(graph.state.code_changes),
                    audit_passed=False,
                    is_simulated=is_simulated,
                    warnings=warnings,
                    duration_seconds=round(time.perf_counter() - t0, 4),
                    dry_run=dry_run,
                    details=details,
                )
            )

        if g1_decision.action == HumanGateAction.REPROMPT:
            if reprompt_count >= max_reprompts:
                graph.state = graph.state.model_copy(
                    update={
                        "phase": "GATE_1",
                        "needs_human_approval": True,
                        "error": f"Gate 1 reprompt limit ({max_reprompts}) exceeded.",
                    }
                )
                return GatePhaseOutcome(
                    terminal_report=RunExecutionReport(
                        ticket_id=graph.task.ticket_id,
                        task_description=current_prompt,
                        status=RunExecutionStatus.GATE_REPROMPT_LIMIT,
                        final_phase="GATE_1",
                        iterations=graph.state.iteration_count,
                        checkpoints_created=checkpoints_created,
                        refined_plan=graph.state.plan,
                        test_files=graph.state.test_files,
                        code_changes_count=len(graph.state.code_changes),
                        audit_passed=False,
                        is_simulated=is_simulated,
                        warnings=warnings,
                        duration_seconds=round(time.perf_counter() - t0, 4),
                        dry_run=dry_run,
                        details=details,
                    )
                )
            return GatePhaseOutcome(reprompt_prompt=g1_decision.new_prompt)

        return GatePhaseOutcome()

    # -- Phases 3/4: implement + audit retry loop ---------------------------

    def _simulated_no_executor_outcome(
        self,
        graph: Any,
        current_prompt: str,
        is_simulated: bool,
        dry_run: bool,
        warnings: list[str],
        details: dict[str, Any],
        checkpoints_created: list[str],
        t0: float,
    ) -> AuditLoopOutcome:
        return AuditLoopOutcome(
            terminal_report=RunExecutionReport(
                ticket_id=graph.task.ticket_id,
                task_description=current_prompt,
                status=RunExecutionStatus.SIMULATED_NO_EXECUTOR,
                final_phase="AUDIT",
                iterations=graph.state.iteration_count,
                checkpoints_created=checkpoints_created,
                refined_plan=graph.state.plan,
                test_files=graph.state.test_files,
                code_changes_count=len(graph.state.code_changes),
                audit_passed=False,
                is_simulated=is_simulated,
                warnings=warnings,
                duration_seconds=round(time.perf_counter() - t0, 4),
                dry_run=dry_run,
                details=details,
            )
        )

    def _executor_failure_outcome(
        self,
        *,
        graph: Any,
        current_prompt: str,
        is_simulated: bool,
        dry_run: bool,
        warnings: list[str],
        details: dict[str, Any],
        checkpoints_created: list[str],
        t0: float,
        exc: Exception,
    ) -> AuditLoopOutcome:
        action = getattr(
            exc, "action_required", "Revise o executor/configuracao e tente novamente."
        )
        msg = f"Code executor failed: {exc}"
        warnings.append(msg)
        details["code_executor_error"] = {"error": str(exc), "action_required": str(action)}
        graph.state = graph.state.model_copy(update={"phase": "IMPLEMENT", "error": msg})
        checkpoints_created.append(graph.save_checkpoint().name)
        return AuditLoopOutcome(
            terminal_report=RunExecutionReport(
                ticket_id=graph.task.ticket_id,
                task_description=current_prompt,
                status=RunExecutionStatus.FAILED,
                final_phase="IMPLEMENT",
                iterations=graph.state.iteration_count,
                checkpoints_created=checkpoints_created,
                refined_plan=graph.state.plan,
                test_files=graph.state.test_files,
                code_changes_count=len(graph.state.code_changes),
                audit_passed=False,
                is_simulated=is_simulated,
                warnings=warnings,
                duration_seconds=round(time.perf_counter() - t0, 4),
                dry_run=dry_run,
                details=details,
            )
        )

    def run_implement_audit_loop(
        self,
        *,
        spec: RevisedPromptSpec,
        dialectical_result: DialecticalLoopResult,
        code_executor: Callable[[str, RevisedPromptSpec], list[CodeDiff] | str] | None,
        dry_run: bool,
        no_executor: bool,
        is_simulated: bool,
        strict_audit: bool,
        current_prompt: str,
        details: dict[str, Any],
        warnings: list[str],
        checkpoints_created: list[str],
        t0: float,
    ) -> AuditLoopOutcome:
        """Run IMPLEMENT then audit (probes + secret/wiring/tests/eval) with bounded retries."""
        graph = self.graph
        code_target = (
            spec.affected_modules[0]
            if spec.affected_modules
            else f"src/{graph.task.ticket_id.lower().replace('-', '_')}.py"
        )
        audit_attempts = 0
        while True:
            audit_attempts += 1
            try:
                graph._run_implement_phase(
                    code_target=code_target,
                    spec=spec,
                    dry_run=dry_run or no_executor,
                    code_executor=code_executor,
                    details=details,
                )
            except (RuntimeError, OSError, ValueError, TimeoutError) as exc:
                return self._executor_failure_outcome(
                    graph=graph,
                    current_prompt=current_prompt,
                    is_simulated=is_simulated,
                    dry_run=dry_run,
                    warnings=warnings,
                    details=details,
                    checkpoints_created=checkpoints_created,
                    t0=t0,
                    exc=exc,
                )

            probes_ok = self._run_hardening_probes(dialectical_result, is_simulated, details)

            checkpoints_created.append(graph.save_checkpoint().name)

            # Fase 4: Portao de Qualidade & Auditoria Estrita
            audit_passed, secret_ok, wiring_ok = self._run_audit_checks(
                probes_ok=probes_ok,
                strict_audit=strict_audit,
                details=details,
                warnings=warnings,
            )

            graph.step_audit(audit_passed)
            details["phase_history"] = list(graph.state.phase_history)
            checkpoints_created.append(graph.save_checkpoint().name)

            if no_executor:
                return self._simulated_no_executor_outcome(
                    graph,
                    current_prompt,
                    is_simulated,
                    dry_run,
                    warnings,
                    details,
                    checkpoints_created,
                    t0,
                )

            next_phase, terminal_status = graph._resolve_audit_outcome(audit_passed, audit_attempts)
            if terminal_status is not None:
                graph.state = graph.state.model_copy(
                    update={
                        "phase": "AUDIT",
                        "error": f"AUDIT failed after {audit_attempts} attempt(s).",
                    }
                )
                return AuditLoopOutcome(
                    terminal_report=RunExecutionReport(
                        ticket_id=graph.task.ticket_id,
                        task_description=current_prompt,
                        status=terminal_status,
                        final_phase="AUDIT",
                        iterations=graph.state.iteration_count,
                        checkpoints_created=checkpoints_created,
                        refined_plan=graph.state.plan,
                        test_files=graph.state.test_files,
                        code_changes_count=len(graph.state.code_changes),
                        audit_passed=False,
                        is_simulated=is_simulated,
                        warnings=warnings,
                        duration_seconds=round(time.perf_counter() - t0, 4),
                        dry_run=dry_run,
                        details=details,
                    )
                )
            if next_phase == "DELIVER":
                return AuditLoopOutcome(
                    audit_passed=audit_passed,
                    secret_ok=secret_ok,
                    wiring_ok=wiring_ok,
                )
            warnings.append(f"AUDIT attempt {audit_attempts} failed; retrying IMPLEMENT.")
            graph.state = graph.state.model_copy(update={"phase": "IMPLEMENT"})

    def _run_hardening_probes(
        self,
        dialectical_result: DialecticalLoopResult,
        is_simulated: bool,
        details: dict[str, Any],
    ) -> bool:
        """Execute the dialectic hardening probes (real run only outside simulation)."""
        probes: list[HardeningProbe] = [
            hardening.probe
            for hardening in (
                dialectical_result.transcendence.hardenings
                if dialectical_result.transcendence
                else []
            )
            if hardening.probe is not None
        ]
        if not probes:
            return True
        probes_ok = True
        if not is_simulated:
            from corporate_engineer.orchestrator.adversarial import ProbeRunner

            probes = ProbeRunner(self.graph.workspace_path).run_many(probes)
            if any(probe.probe_target for probe in probes):
                probes_ok = self.graph._probes_all_green(probes)
        details["hardening_probes"] = [probe.model_dump() for probe in probes]
        return probes_ok

    def _run_audit_checks(
        self, *, probes_ok: bool, strict_audit: bool, details: dict[str, Any], warnings: list[str]
    ) -> tuple[bool, bool, bool]:
        """Run the Phase 4 static/runtime audits; returns (audit_passed, secret_ok, wiring_ok)."""
        from corporate_engineer.eval.scorecard import SemanticCodeEvaluator
        from corporate_engineer.quality.contract_enforcer import ContractEnforcer

        graph = self.graph
        secret_scan = graph.quality_runner.run_secret_scan()
        details["secret_scan"] = secret_scan
        secret_ok = audit_passed = bool(secret_scan.get("passed", False))
        try:
            wiring_audit = graph.quality_runner.run_wiring_audit(strict_reachability=strict_audit)
        except TypeError:
            wiring_audit = graph.quality_runner.run_wiring_audit()
        details["wiring_audit"] = wiring_audit
        wiring_ok = bool(wiring_audit.get("passed", False))
        if strict_audit and not wiring_ok:
            audit_passed = False
        if strict_audit and audit_passed:
            details["structure_audit"] = structure = graph.quality_runner.run_structure_audit()
            audit_passed = bool(structure.get("passed", False))
            safe = {
                "adr-integrity",
                "registry-truth",
                "agents-reachability",
                "spec-traceability",
                "threat-traceability",
                "glossary-drift",
                "encoding-hygiene",
                "flaky-quarantine",
            }
            viols = [
                v
                for v in ContractEnforcer(workspace_root=graph.workspace_path)
                .audit(scope="all")
                .violations
                if v.contract_id in safe
            ]
            blocking = [v.model_dump() for v in viols if v.severity == "BLOCK"]
            details["contract_audit"] = {
                "scope": "docs-safe",
                "passed": not blocking,
                "blocking": blocking,
                "warnings": [v.model_dump() for v in viols if v.severity != "BLOCK"],
            }
            audit_passed = audit_passed and not blocking
        test_run_details: dict[str, Any] = {}
        if strict_audit and audit_passed:
            test_run_details = graph.quality_runner.run_tests(
                timeout=resolve_test_timeout(default_timeout=DEFAULT_FULL_SUITE_TIMEOUT_SECONDS)
            )
            audit_passed = bool(test_run_details.get("passed", False))
        details["test_run"] = test_run_details
        eval_report = SemanticCodeEvaluator(workspace_root=graph.workspace_path).evaluate()
        details["semantic_evaluation"] = eval_report.model_dump()
        if not probes_ok:
            audit_passed = False
            warnings.append("Executable hardening probes are not GREEN; AUDIT failed (IMP-0066).")
        audit_passed = audit_passed and not (strict_audit and not eval_report.passed_gate)
        return audit_passed, secret_ok, wiring_ok

    # -- Orchestration loop ------------------------------------------------

    def run_pipeline_loop(
        self,
        *,
        dry_run: bool,
        strict_audit: bool,
        code_executor: Callable[[str, RevisedPromptSpec], list[CodeDiff] | str] | None,
        gate_handler: Callable[[GateAdvisoryReport], GateHumanDecision] | None,
        max_reprompts: int,
        auto_approve_gates: bool,
        no_executor: bool,
        is_simulated: bool,
        checkpoints_created: list[str],
        warnings: list[str],
        details: dict[str, Any],
        t0: float,
    ) -> LoopOutcome:
        """Drive phases 1-1.7, TDD, IMPLEMENT/AUDIT and both Gates until delivery.

        Returns a terminal report when a phase blocks, otherwise the (possibly
        reprompted) prompt ready for the DELIVER phase.
        """
        from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator

        graph = self.graph
        current_prompt = graph.task.description
        reprompt_count = 0
        anticipator = ProactiveAnticipator(
            workspace_path=graph.workspace_path,
            router=graph._router,
        )
        while True:
            planning = self.run_planning_dialectic_phase(
                current_prompt=current_prompt,
                anticipator=anticipator,
                strict_audit=strict_audit,
                details=details,
                checkpoints_created=checkpoints_created,
                warnings=warnings,
                is_simulated=is_simulated,
                dry_run=dry_run,
                t0=t0,
            )
            if planning.terminal_report is not None:
                return LoopOutcome(current_prompt, planning.terminal_report)

            gate_1_outcome = self.run_gate_1_phase(
                current_prompt=current_prompt,
                anticipation_plan=planning.anticipation_plan,
                adversarial_verdict=planning.dialectical_result.verdict,
                gate_handler=gate_handler,
                auto_approve_gates=auto_approve_gates,
                max_reprompts=max_reprompts,
                reprompt_count=reprompt_count,
                warnings=warnings,
                details=details,
                checkpoints_created=checkpoints_created,
                is_simulated=is_simulated,
                dry_run=dry_run,
                t0=t0,
            )
            if gate_1_outcome.terminal_report is not None:
                return LoopOutcome(current_prompt, gate_1_outcome.terminal_report)
            if gate_1_outcome.reprompt_prompt is not None:
                reprompt_count, current_prompt = advance_gate_reprompt(
                    gate_1_outcome.reprompt_prompt, reprompt_count, current_prompt
                )
                continue

            checkpoints_created.append(
                self.run_tdd_phase(planning.spec, dry_run=dry_run or no_executor, details=details)
            )

            audit_loop = self.run_implement_audit_loop(
                spec=planning.spec,
                dialectical_result=planning.dialectical_result,
                code_executor=code_executor,
                dry_run=dry_run,
                no_executor=no_executor,
                is_simulated=is_simulated,
                strict_audit=strict_audit,
                current_prompt=current_prompt,
                details=details,
                warnings=warnings,
                checkpoints_created=checkpoints_created,
                t0=t0,
            )
            if audit_loop.terminal_report is not None:
                return LoopOutcome(current_prompt, audit_loop.terminal_report)

            PhaseEventRecorder.record(GATE_2, ENGINE_AUDIT)
            gate_2_outcome = self.run_gate_2_phase(
                current_prompt=current_prompt,
                anticipation_plan=planning.anticipation_plan,
                audit_passed=audit_loop.audit_passed,
                secret_ok=audit_loop.secret_ok,
                wiring_ok=audit_loop.wiring_ok,
                gate_handler=gate_handler,
                auto_approve_gates=auto_approve_gates,
                max_reprompts=max_reprompts,
                reprompt_count=reprompt_count,
                warnings=warnings,
                details=details,
                checkpoints_created=checkpoints_created,
                is_simulated=is_simulated,
                dry_run=dry_run,
                t0=t0,
            )
            if gate_2_outcome.terminal_report is not None:
                return LoopOutcome(current_prompt, gate_2_outcome.terminal_report)
            if gate_2_outcome.reprompt_prompt is not None:
                reprompt_count, current_prompt = advance_gate_reprompt(
                    gate_2_outcome.reprompt_prompt, reprompt_count, current_prompt
                )
                continue
            return LoopOutcome(current_prompt)
