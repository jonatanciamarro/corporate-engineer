"""
Autonomous Engineering Graph managing deterministic FSM transitions,
checkpointing, rollback recovery and parallel stage execution.
"""

import concurrent.futures
import json
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from corporate_engineer.models import (
    AdversarialVerdict,
    AgentState,
    CodeDiff,
    DialecticalLoopResult,
    GateAdvisoryReport,
    GateHumanDecision,
    HardeningProbe,
    HumanGateAction,
    NodeExecutionResult,
    ProbeOutcome,
    RedTeamAttackReport,
    RedTeamVerdictStatus,
    RevisedPromptSpec,
    RunExecutionReport,
    RunExecutionStatus,
    SwarmGateOutcome,
    TaskInput,
    TestResult,
    TraceReport,
    TranscendencePlan,
)
from corporate_engineer.orchestrator.frontier_advisor import FrontierStaffAdvisorEngine
from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine
from corporate_engineer.quality.phase_contract import (
    ENGINE_ADVISORY,
    ENGINE_AUDIT,
    ENGINE_MENTOR,
    GATE_1,
    GATE_2,
    PhaseEventRecorder,
)
from corporate_engineer.telemetry.tracer import AgentTracer

PIPELINE_PHASES: tuple[str, ...] = (
    "PLANNING",
    "RED_TEAM",
    "TRANSCENDENCE",
    "REVERIFY",
    "TDD",
    "IMPLEMENT",
    "AUDIT",
    "DELIVER",
)

PIPELINE_TRANSITIONS: tuple[dict[str, str], ...] = (
    {"from": "PLANNING", "to": "RED_TEAM", "trigger": "step_plan(include_adversarial=True)"},
    {"from": "RED_TEAM", "to": "TRANSCENDENCE", "trigger": "step_red_team"},
    {"from": "TRANSCENDENCE", "to": "REVERIFY", "trigger": "step_transcend"},
    {"from": "REVERIFY", "to": "TDD", "trigger": "step_reverify(VERIFIED/BYPASSED)"},
    {"from": "REVERIFY", "to": "TRANSCENDENCE", "trigger": "step_reverify(HARDEN_REQUIRED)"},
    {"from": "TDD", "to": "IMPLEMENT", "trigger": "step_tdd"},
    {"from": "IMPLEMENT", "to": "AUDIT", "trigger": "step_implement"},
    {"from": "AUDIT", "to": "DELIVER", "trigger": "step_audit(passed=True)"},
    {"from": "AUDIT", "to": "IMPLEMENT", "trigger": "step_audit(passed=False)"},
)


class AutonomousEngineeringGraph:
    def __init__(
        self,
        task: TaskInput,
        router: Any | None = None,
        test_runner: Callable[[str], TestResult] | None = None,
    ) -> None:
        self.task = task
        self._router: Any | None = router
        self._test_runner: Callable[[str], TestResult] | None = test_runner
        self.state = AgentState(task=task)
        self.tracer = AgentTracer(service_name="corporate-engineer")
        self.staff_mentor = StaffMentorEngine(workspace_root=self.workspace_path)
        from corporate_engineer.quality.gate import QualityGateRunner

        self.quality_runner = QualityGateRunner(project_root=self.workspace_path)

    @property
    def workspace_path(self) -> Path:
        return Path(self.task.workspace_path)

    def record_iteration(self) -> int:
        next_count = self.state.iteration_count + 1
        self.state = self.state.model_copy(update={"iteration_count": next_count})
        return next_count

    def is_budget_exceeded(self) -> bool:
        return self.state.iteration_count >= self.task.max_iterations

    def _append_phase(self, phase_name: str) -> list[str]:
        """Return a new phase history list with `phase_name` appended cleanly."""
        return [*self.state.phase_history, phase_name]

    def step_plan(self, plan_text: str, *, include_adversarial: bool = False) -> AgentState:
        with self.tracer.span("dag.node.planning", attributes={"phase": "PLANNING"}):
            next_phase = "RED_TEAM" if include_adversarial else "TDD"
            self.state = self.state.model_copy(
                update={
                    "iteration_count": self.state.iteration_count + 1,
                    "plan": plan_text,
                    "phase": next_phase,
                    "phase_history": self._append_phase("PLANNING"),
                }
            )
            return self.state

    def step_red_team(
        self,
        attack_report: RedTeamAttackReport | None = None,
        *,
        plan_text: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> AgentState:
        """Execute or record Phase 1.5 (Adversarial Red Team Attack) -> TRANSCENDENCE."""
        from corporate_engineer.orchestrator.adversarial import AdversarialRedTeam

        with self.tracer.span("dag.node.red_team", attributes={"phase": "RED_TEAM"}):
            effective_plan = plan_text or self.state.plan or self.task.description
            report = attack_report or AdversarialRedTeam().attack(
                plan_id=self.task.ticket_id,
                plan_text=effective_plan,
                context=context,
            )
            contracts = {**self.state.contracts, "red_team_attack": report.model_dump()}
            self.state = self.state.model_copy(
                update={
                    "iteration_count": self.state.iteration_count + 1,
                    "contracts": contracts,
                    "phase": "TRANSCENDENCE",
                    "phase_history": self._append_phase("RED_TEAM"),
                }
            )
            return self.state

    def step_transcend(
        self,
        transcendence_plan: TranscendencePlan | None = None,
        *,
        attack_report: RedTeamAttackReport | None = None,
        plan_text: str | None = None,
    ) -> AgentState:
        """Execute or record Phase 1.6 (Architecture Transcendence) -> REVERIFY."""
        from corporate_engineer.orchestrator.adversarial import ArchitectureTranscender

        with self.tracer.span("dag.node.transcendence", attributes={"phase": "TRANSCENDENCE"}):
            effective_plan = plan_text or self.state.plan or self.task.description
            if transcendence_plan is None:
                effective_attack = attack_report
                if effective_attack is None:
                    raw_attack = self.state.contracts.get("red_team_attack")
                    effective_attack = (
                        RedTeamAttackReport.model_validate(raw_attack)
                        if isinstance(raw_attack, dict)
                        else RedTeamAttackReport(plan_id=self.task.ticket_id)
                    )
                t_plan = ArchitectureTranscender().transcend(
                    plan_id=self.task.ticket_id,
                    original_plan=effective_plan,
                    attack_report=effective_attack,
                )
            else:
                t_plan = transcendence_plan

            contracts = {**self.state.contracts, "transcendence": t_plan.model_dump()}
            self.state = self.state.model_copy(
                update={
                    "iteration_count": self.state.iteration_count + 1,
                    "contracts": contracts,
                    "structural_invariants": list(t_plan.structural_invariants),
                    "phase": "REVERIFY",
                    "phase_history": self._append_phase("TRANSCENDENCE"),
                }
            )
            return self.state

    def step_reverify(
        self,
        dialectical_result: DialecticalLoopResult | None = None,
        *,
        strict_adversarial: bool = False,
    ) -> AgentState:
        """Execute or record Phase 1.7 (Re-Verification & Chaos Matrix) -> TDD (or block)."""
        from corporate_engineer.orchestrator.adversarial import AdversarialRedTeam

        with self.tracer.span("dag.node.reverify", attributes={"phase": "REVERIFY"}):
            red_team = AdversarialRedTeam()
            if dialectical_result is not None:
                verdict = dialectical_result.verdict
                invariants = (
                    list(dialectical_result.transcendence.structural_invariants)
                    if dialectical_result.transcendence is not None
                    else list(self.state.structural_invariants)
                )
                reverify_report = dialectical_result.re_verification
            else:
                raw_t = self.state.contracts.get("transcendence")
                t_plan = (
                    TranscendencePlan.model_validate(raw_t)
                    if isinstance(raw_t, dict)
                    else TranscendencePlan(
                        plan_id=self.task.ticket_id,
                        structural_invariants=list(self.state.structural_invariants),
                        residual_risk="LOW",
                    )
                )
                raw_a = self.state.contracts.get("red_team_attack")
                attack_report = (
                    RedTeamAttackReport.model_validate(raw_a) if isinstance(raw_a, dict) else None
                )
                reverify_report = red_team.re_verify(t_plan, attack_report=attack_report)
                status = (
                    RedTeamVerdictStatus.VERIFIED
                    if not reverify_report.is_blocked
                    else RedTeamVerdictStatus.HARDEN_REQUIRED
                )
                verdict = AdversarialVerdict(
                    status=status,
                    iterations_completed=1,
                    unresolved_vulnerabilities=[v.id for v in reverify_report.vulnerabilities],
                    chaos_matrix=red_team.generate_chaos_matrix(t_plan),
                    confidence_score=0.98 if status == RedTeamVerdictStatus.VERIFIED else 0.5,
                )
                invariants = list(t_plan.structural_invariants)

            is_blocked = strict_adversarial and verdict.status in (
                RedTeamVerdictStatus.HARDEN_REQUIRED,
                RedTeamVerdictStatus.REJECTED,
            )
            contracts = {
                **self.state.contracts,
                "re_verification": reverify_report.model_dump() if reverify_report else None,
            }
            next_phase = "REVERIFY" if is_blocked else "TDD"
            error_msg = (
                f"Adversarial Gate blocked TDD: status={verdict.status.value}"
                if is_blocked
                else None
            )
            self.state = self.state.model_copy(
                update={
                    "iteration_count": self.state.iteration_count + 1,
                    "contracts": contracts,
                    "adversarial_verdict": verdict,
                    "chaos_matrix": list(verdict.chaos_matrix),
                    "structural_invariants": invariants,
                    "phase": next_phase,
                    "phase_history": self._append_phase("REVERIFY"),
                    "error": error_msg,
                }
            )
            return self.state

    def _sanitize_test_output(self, text: str, limit: int = 2000) -> str:
        """Truncate and suppress test output that may contain credentials (IMP-0062)."""
        if not text:
            return ""
        try:
            from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner

            findings = CanonicalSecretScanner().scan_text(text)
        except Exception:  # noqa: BLE001
            findings = []
        if findings:
            return f"[output suppressed: {len(findings)} potential secret(s) detected]"
        return text if len(text) <= limit else f"{text[:limit]}... [truncated]"

    def _run_test_file(self, test_file: str, timeout_seconds: float = 300.0) -> TestResult:
        """Execute one pytest target and return an honest, sanitized result."""
        command = [sys.executable, "-m", "pytest", "-q", test_file]
        display = " ".join(command)
        try:
            completed = subprocess.run(
                command,
                cwd=str(self.workspace_path),
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return TestResult(
                command=display,
                exit_code=-1,
                stdout="",
                stderr=f"Timeout after {timeout_seconds}s",
                passed=False,
                failures_detected=["timeout"],
            )
        except OSError as exc:
            return TestResult(
                command=display,
                exit_code=-1,
                stdout="",
                stderr=str(exc),
                passed=False,
                failures_detected=["spawn error"],
            )

        stdout = completed.stdout or ""
        failures = [
            line.strip() for line in stdout.splitlines() if line.strip().startswith("FAILED")
        ][:10]
        return TestResult(
            command=display,
            exit_code=completed.returncode,
            stdout=self._sanitize_test_output(stdout),
            stderr=self._sanitize_test_output(completed.stderr or ""),
            passed=completed.returncode == 0,
            failures_detected=failures,
        )

    def step_tdd(
        self,
        test_file: str,
        *,
        run_test: Callable[[str], TestResult] | None = None,
        dry_run: bool = False,
    ) -> AgentState:
        """Require an observed RED before advancing to IMPLEMENT (IMP-0062 / ADR-057)."""
        with self.tracer.span("dag.node.tdd", attributes={"phase": "TDD", "test_file": test_file}):
            if dry_run:
                result = TestResult(
                    command=f"pytest -q {test_file}",
                    exit_code=-1,
                    stdout="SIMULATED (dry-run: test not executed)",
                    stderr="",
                    passed=False,
                    failures_detected=["simulated"],
                    simulated=True,
                )
                advance = True
                error: str | None = None
            else:
                runner = run_test or self._test_runner or self._run_test_file
                result = runner(test_file)
                advance = not result.passed
                error = (
                    None if advance else "TDD RED not observed: test passed before implementation."
                )

            new_test_files = (
                [*self.state.test_files, test_file]
                if test_file not in self.state.test_files
                else list(self.state.test_files)
            )
            self.state = self.state.model_copy(
                update={
                    "iteration_count": self.state.iteration_count + 1,
                    "test_files": new_test_files,
                    "test_results": [*self.state.test_results, result],
                    "phase_history": self._append_phase("TDD"),
                    "phase": "IMPLEMENT" if advance else "TDD",
                    "error": error,
                    "needs_human_approval": not advance,
                }
            )
            return self.state

    def step_implement(
        self,
        code_file: str,
        code: str,
        explanation: str = "Implementation",
        original_content: str | None = None,
    ) -> AgentState:
        with self.tracer.span(
            "dag.node.implement", attributes={"phase": "IMPLEMENT", "code_file": code_file}
        ):
            diff = CodeDiff(
                file_path=code_file,
                original_content=original_content,
                new_content=code,
                explanation=explanation,
            )
            self.state = self.state.model_copy(
                update={
                    "iteration_count": self.state.iteration_count + 1,
                    "code_changes": [*self.state.code_changes, diff],
                    "phase": "AUDIT",
                    "phase_history": self._append_phase("IMPLEMENT"),
                }
            )
            return self.state

    def step_audit(self, all_passed: bool) -> AgentState:
        with self.tracer.span(
            "dag.node.audit", attributes={"phase": "AUDIT", "passed": all_passed}
        ):
            next_phase = "DELIVER" if all_passed else "IMPLEMENT"
            needs_approval = True if all_passed else self.state.needs_human_approval
            self.state = self.state.model_copy(
                update={
                    "iteration_count": self.state.iteration_count + 1,
                    "phase": next_phase,
                    "phase_history": self._append_phase("AUDIT"),
                    "needs_human_approval": needs_approval,
                }
            )
            return self.state

    def _run_swarm_review(self, advisory: GateAdvisoryReport, topic: str) -> GateAdvisoryReport:
        """Attach a multi-perspective swarm consensus to a Gate advisory (IMP-0067)."""
        try:
            from corporate_engineer.orchestrator.swarm import SwarmCoordinator

            coordinator = SwarmCoordinator(workspace_path=self.workspace_path)
            coordinator.role_executor = coordinator.default_gate_executor()
            review = coordinator.run_consensus(
                target_description=topic,
                reviewer_roles=["architect", "security-reviewer", "tdd-guide"],
            )
        except Exception as exc:  # noqa: BLE001
            return advisory.model_copy(
                update={
                    "swarm_executed": False,
                    "swarm_consensus_summary": f"swarm error: {type(exc).__name__}: {exc}",
                }
            )

        consensus = review.aggregated_consensus
        if review.skipped_tasks > 0 or consensus.startswith("REJECTED"):
            outcome = SwarmGateOutcome.REJECTED
        elif consensus.startswith("APPROVED"):
            outcome = SwarmGateOutcome.APPROVED
        else:
            outcome = SwarmGateOutcome.INSUFFICIENT

        update: dict[str, Any] = {
            "swarm_executed": bool(review.results),
            "swarm_outcome": outcome,
            "swarm_consensus_summary": consensus[:300],
            "swarm_roles_skipped": review.skipped_tasks,
        }
        if outcome == SwarmGateOutcome.REJECTED:
            update["recommended_action"] = (
                HumanGateAction.DENY if review.skipped_tasks > 0 else HumanGateAction.REPROMPT
            )
        return advisory.model_copy(update=update)

    def step_gate_1(
        self,
        *,
        topic: str | None = None,
        risk_level: str = "MEDIUM",
        target_files: list[str] | None = None,
        adversarial_verdict: AdversarialVerdict | None = None,
    ) -> GateAdvisoryReport:
        """Execute automatic Frontier Staff Advisor Gate 1 assessment (post-REVERIFY, pre-TDD)."""
        with self.tracer.span("dag.gate.1.advisory", attributes={"gate": "GATE_1"}):
            advisor = FrontierStaffAdvisorEngine(workspace_root=self.workspace_path)
            report = advisor.advise_gate_1(
                ticket_id=self.task.ticket_id,
                topic=topic or self.task.description,
                risk_level=risk_level,
                target_files=target_files,
                adversarial_verdict=adversarial_verdict or self.state.adversarial_verdict,
                plan_text=self.state.plan or "",
            )
            PhaseEventRecorder.record(GATE_1, ENGINE_ADVISORY)
            report = self._run_swarm_review(report, topic or self.task.description)
            mentor_brief = self.staff_mentor.build_brief(
                topic=topic or self.task.description,
                risk_level=risk_level,
                domain="architecture",
                target_files=target_files,
                adversarial_verdict=adversarial_verdict or self.state.adversarial_verdict,
            )
            report = report.model_copy(
                update={"mentor_summary": self.staff_mentor.format_compact_hook_tag(mentor_brief)}
            )
            PhaseEventRecorder.record(GATE_1, ENGINE_MENTOR)
            contracts = {
                **self.state.contracts,
                "gate_1_advisory": report.model_dump(),
                "gate_1_mentor": mentor_brief.model_dump(),
            }
            self.state = self.state.model_copy(
                update={
                    "gate_1_advisory": report,
                    "contracts": contracts,
                }
            )
            return report

    def step_gate_2(
        self,
        *,
        topic: str | None = None,
        audit_passed: bool = True,
        risk_level: str = "MEDIUM",
        target_files: list[str] | None = None,
        test_summary: str = "",
        secret_scan_passed: bool = True,
        wiring_passed: bool = True,
    ) -> GateAdvisoryReport:
        """Execute automatic Frontier Staff Advisor Gate 2 assessment (post-AUDIT, pre-DELIVER)."""
        with self.tracer.span("dag.gate.2.advisory", attributes={"gate": "GATE_2"}):
            advisor = FrontierStaffAdvisorEngine(workspace_root=self.workspace_path)
            report = advisor.advise_gate_2(
                ticket_id=self.task.ticket_id,
                topic=topic or self.task.description,
                audit_passed=audit_passed,
                risk_level=risk_level,
                target_files=target_files,
                test_summary=test_summary,
                secret_scan_passed=secret_scan_passed,
                wiring_passed=wiring_passed,
                code_changes_count=len(self.state.code_changes),
            )
            PhaseEventRecorder.record(GATE_2, ENGINE_ADVISORY)
            report = self._run_swarm_review(report, topic or self.task.description)
            mentor_brief = self.staff_mentor.build_brief(
                topic=topic or self.task.description,
                risk_level=risk_level,
                domain="quality",
                target_files=target_files,
                adversarial_verdict=self.state.adversarial_verdict,
            )
            report = report.model_copy(
                update={"mentor_summary": self.staff_mentor.format_compact_hook_tag(mentor_brief)}
            )
            PhaseEventRecorder.record(GATE_2, ENGINE_MENTOR)
            contracts = {
                **self.state.contracts,
                "gate_2_advisory": report.model_dump(),
                "gate_2_mentor": mentor_brief.model_dump(),
            }
            self.state = self.state.model_copy(
                update={
                    "gate_2_advisory": report,
                    "contracts": contracts,
                }
            )
            return report

    def _evaluate_gate_handler(
        self,
        advisory: GateAdvisoryReport,
        gate_handler: Callable[[GateAdvisoryReport], GateHumanDecision] | None,
        warnings: list[str],
        allow_auto_approve: bool = False,
    ) -> GateHumanDecision:
        """Invoke the human gate handler; fail closed unless auto-approve is explicit."""
        if gate_handler is None:
            if allow_auto_approve and advisory.recommended_action == HumanGateAction.CONFIRM:
                decision = GateHumanDecision(
                    gate_phase=advisory.gate_phase,
                    action=HumanGateAction.CONFIRM,
                    decided_by="auto-approved-flag",
                    rationale=("--auto-approve-gates explicit flag; advisor recommended CONFIRM."),
                    auto_approved=True,
                )
                warnings.append(
                    f"Gate {advisory.gate_phase.value} auto-approved via --auto-approve-gates."
                )
            else:
                reason = (
                    f"Advisor recommended {advisory.recommended_action.value}; "
                    "auto-approve only applies to CONFIRM."
                    if allow_auto_approve
                    else "No gate_handler attached; pass --auto-approve-gates for non-interactive runs."
                )
                decision = GateHumanDecision(
                    gate_phase=advisory.gate_phase,
                    action=HumanGateAction.DENY,
                    decided_by="fail-closed-default",
                    rationale=reason,
                )
                warnings.append(f"Gate {advisory.gate_phase.value} denied (fail-closed): {reason}")
        else:
            try:
                raw_decision = gate_handler(advisory)
                if isinstance(raw_decision, GateHumanDecision):
                    decision = raw_decision
                else:
                    raise TypeError("gate_handler must return GateHumanDecision")
            except Exception as exc:  # noqa: BLE001
                warnings.append(
                    f"Gate handler error at {advisory.gate_phase.value} (fail-closed): {exc}"
                )
                decision = GateHumanDecision(
                    gate_phase=advisory.gate_phase,
                    action=HumanGateAction.DENY,
                    decided_by="fail-closed-guard",
                    rationale=f"Fail-closed due to gate_handler exception: {exc}",
                )

        self.state = self.state.model_copy(
            update={"gate_history": [*self.state.gate_history, decision]}
        )
        return decision

    def execute_step(self) -> AgentState:
        """Advance the graph by one real step based on the current phase (IMP-0062)."""
        phase = self.state.phase
        if phase == "PLANNING":
            return self.step_plan(self.task.description, include_adversarial=True)
        if phase == "RED_TEAM":
            return self.step_red_team()
        if phase == "TRANSCENDENCE":
            return self.step_transcend()
        if phase == "REVERIFY":
            return self.step_reverify()
        if phase == "TDD":
            if not self.state.test_files:
                self.state = self.state.model_copy(
                    update={
                        "error": "TDD requires a recorded test file (none in state.test_files)."
                    }
                )
                return self.state
            return self.step_tdd(self.state.test_files[-1])
        if phase == "IMPLEMENT":
            self.state = self.state.model_copy(
                update={
                    "error": (
                        "IMPLEMENT requires a code executor or a pending diff; "
                        f"{len(self.state.code_changes)} diff(s) already recorded."
                    )
                }
            )
            return self.state
        if phase == "AUDIT":
            if not self.state.test_files:
                self.state = self.state.model_copy(
                    update={"error": "AUDIT requires a recorded test file."}
                )
                return self.state
            result = (self._test_runner or self._run_test_file)(self.state.test_files[-1])
            self.state = self.state.model_copy(
                update={"test_results": [*self.state.test_results, result]}
            )
            return self.step_audit(result.passed)
        return self.state

    @staticmethod
    def _probes_all_green(probes: list[HardeningProbe]) -> bool:
        """True when every executable probe proved the mitigation (vacuous when empty)."""
        return all(probe.outcome == ProbeOutcome.GREEN for probe in probes)

    @staticmethod
    def _resolve_audit_outcome(
        audit_passed: bool, attempts: int, max_attempts: int = 3
    ) -> tuple[str, RunExecutionStatus | None]:
        """Decide the next phase and terminal status after an AUDIT result (ADR-057)."""
        if audit_passed:
            return "DELIVER", None
        if attempts < max_attempts:
            return "IMPLEMENT", None
        return "AUDIT", RunExecutionStatus.FAILED

    def _run_implement_phase(
        self,
        code_target: str,
        spec: RevisedPromptSpec,
        dry_run: bool,
        code_executor: Callable[[str, RevisedPromptSpec], list[CodeDiff] | str] | None,
        details: dict[str, Any],
    ) -> None:
        """Execute Phase 3 (IMPLEMENT) via custom code_executor or deterministic AST pipeline."""
        from corporate_engineer.eval.fixer import ASTSelfHealingFixer

        fixer = ASTSelfHealingFixer(router=self._router)
        src_dir = self.workspace_path / "src"
        if src_dir.exists():
            fix_report = fixer.fix_workspace(src_dir, dry_run=dry_run)
            details["ast_fix_report"] = fix_report.model_dump()
        else:
            target_file = self.workspace_path / code_target
            if target_file.exists():
                fix_report = fixer.fix_file(target_file, dry_run=dry_run)
                details["ast_fix_report"] = fix_report.model_dump()

        if code_executor is not None:
            executor_result = code_executor(code_target, spec)
            if isinstance(executor_result, list):
                if not executor_result:
                    self.step_implement(
                        code_target,
                        f"# Custom code executor returned 0 diffs for {self.task.ticket_id}",
                        explanation=(
                            f"Custom code executor execution for {self.task.ticket_id} (no diffs)"
                        ),
                    )
                else:
                    for diff in executor_result:
                        self.step_implement(
                            diff.file_path,
                            diff.new_content,
                            explanation=diff.explanation,
                            original_content=diff.original_content,
                        )
            elif isinstance(executor_result, CodeDiff):
                self.step_implement(
                    executor_result.file_path,
                    executor_result.new_content,
                    explanation=executor_result.explanation,
                    original_content=executor_result.original_content,
                )
            else:
                self.step_implement(
                    code_target,
                    str(executor_result),
                    explanation=f"Custom code executor output for {self.task.ticket_id}",
                )
            return

        ast_fixes_count = details.get("ast_fix_report", {}).get("files_modified", 0)
        code_desc = (
            f"# Deterministic pipeline pass (ASTSelfHealingFixer, dry_run={dry_run}, "
            f"files_modified={ast_fixes_count}) for {self.task.ticket_id}\n"
            f"# Intent: {spec.core_intent}"
        )
        self.step_implement(
            code_target,
            code_desc,
            explanation=(
                f"Passagem determinÃ­stica de pipeline (ASTSelfHealingFixer) para {self.task.ticket_id}"
            ),
        )

    def run_pipeline(
        self,
        dry_run: bool = False,
        auto_deliver: bool = True,
        strict_audit: bool = True,
        code_executor: Callable[[str, RevisedPromptSpec], list[CodeDiff] | str] | None = None,
        gate_handler: Callable[[GateAdvisoryReport], GateHumanDecision] | None = None,
        max_reprompts: int = 2,
        create_pr: bool = False,
        allow_web_auth: bool = False,
        auto_approve_gates: bool = False,
    ) -> RunExecutionReport:
        """Executa o ciclo de vida completo de engenharia corporativa autÃ´noma:

        PLANNING -> RED_TEAM -> TRANSCENDENCE -> REVERIFY -> GATE 1 -> TDD -> IMPLEMENT ->
        AUDIT -> GATE 2 -> DELIVER com checkpoints, subagente conselheiro e telemetria.
        """
        t0 = time.perf_counter()
        checkpoints_created: list[str] = []
        no_executor = (not dry_run) and (code_executor is None)
        is_simulated = dry_run or no_executor
        warnings: list[str] = []
        if dry_run:
            warnings.append(
                "Dry-run simulation mode active: source mutations and remote git push are disabled."
            )
        if no_executor:
            warnings.append(
                "No code_executor provided for live run (dry_run=False); "
                "delivery blocked (SIMULATED_NO_EXECUTOR)."
            )
        execution_mode = (
            "custom-code-executor" if code_executor is not None else "deterministic-pipeline"
        )
        details: dict[str, Any] = {
            "execution_mode": execution_mode,
            "is_simulated": is_simulated,
        }

        current_prompt = self.task.description
        reprompt_count = 0

        with self.tracer.span(
            "dag.lifecycle.pipeline",
            attributes={
                "ticket_id": self.task.ticket_id,
                "dry_run": dry_run,
                "execution_mode": execution_mode,
                "is_simulated": is_simulated,
            },
        ):
            from corporate_engineer.eval.scorecard import SemanticCodeEvaluator
            from corporate_engineer.orchestrator.adversarial import AdversarialLoopCoordinator
            from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
            from corporate_engineer.quality.surgical_runner import SurgicalTestRunner

            anticipator = ProactiveAnticipator(
                workspace_path=self.workspace_path,
                router=self._router,
            )
            while True:
                # Fase 1: Planejamento & AntecipaÃ§Ã£o Proativa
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
                        else f"Plano de Engenharia para {self.task.ticket_id}"
                    )
                )

                # Fase 1 -> 1.5 -> 1.6 -> 1.7: Planejamento & Loop DialÃ©tico Tri-FÃ¡sico (ADR-028 / ADR-039)
                self.step_plan(plan_text, include_adversarial=True)
                cp1 = self.save_checkpoint()
                checkpoints_created.append(cp1.name)

                dialectical_coord = AdversarialLoopCoordinator()
                dialectical_res = dialectical_coord.run_dialectical_loop(
                    plan_id=self.task.ticket_id,
                    plan_text=plan_text,
                    risk_level=getattr(anticipation_plan, "risk_level", "MEDIUM"),
                )
                self.step_red_team(attack_report=dialectical_res.initial_attack)
                cp_rt = self.save_checkpoint()
                checkpoints_created.append(cp_rt.name)

                baseline_transcendence = dialectical_res.transcendence or TranscendencePlan(
                    plan_id=self.task.ticket_id,
                    transcended_architecture=(
                        "Fast-Path Bypass: Arquitetura validada sem vulnerabilidades crÃ­ticas."
                    ),
                    structural_invariants=[],
                    residual_risk="LOW",
                )
                self.step_transcend(transcendence_plan=baseline_transcendence)
                cp_tr = self.save_checkpoint()
                checkpoints_created.append(cp_tr.name)

                self.step_reverify(
                    dialectical_result=dialectical_res, strict_adversarial=strict_audit
                )
                cp_rv = self.save_checkpoint()
                checkpoints_created.append(cp_rv.name)

                details["adversarial_verdict"] = dialectical_res.verdict.status.value
                details["chaos_matrix"] = [
                    c.model_dump() for c in dialectical_res.verdict.chaos_matrix
                ]
                details["chaos_tdd_scenarios"] = [
                    c.tdd_scenario for c in dialectical_res.verdict.chaos_matrix
                ]
                details["dialectical_result"] = dialectical_res.model_dump()
                details["phase_history"] = list(self.state.phase_history)

                if self.state.phase == "REVERIFY":
                    warnings.append(
                        self.state.error
                        or "Adversarial Phase 1.7 blocked TDD (HARDEN_REQUIRED under strict_audit)."
                    )
                    return RunExecutionReport(
                        ticket_id=self.task.ticket_id,
                        task_description=current_prompt,
                        status=RunExecutionStatus.AUDIT_FAILED,
                        final_phase=self.state.phase,
                        iterations=self.state.iteration_count,
                        checkpoints_created=checkpoints_created,
                        refined_plan=self.state.plan,
                        test_files=self.state.test_files,
                        code_changes_count=len(self.state.code_changes),
                        audit_passed=False,
                        is_simulated=is_simulated,
                        warnings=warnings,
                        duration_seconds=round(time.perf_counter() - t0, 4),
                        dry_run=dry_run,
                        details=details,
                    )

                # GATE 1 automÃ¡tico (Frontier Staff Advisor + confirmaÃ§Ã£o humana)
                g1_advisory = self.step_gate_1(
                    topic=current_prompt,
                    risk_level=getattr(anticipation_plan, "risk_level", "MEDIUM"),
                    target_files=list(anticipation_plan.blast_radius_estimate),
                    adversarial_verdict=dialectical_res.verdict,
                )
                details["gate_1_advisory"] = g1_advisory.model_dump()
                g1_decision = self._evaluate_gate_handler(
                    g1_advisory,
                    gate_handler,
                    warnings,
                    allow_auto_approve=auto_approve_gates,
                )
                details["gate_history"] = [d.model_dump() for d in self.state.gate_history]

                if g1_decision.action == HumanGateAction.DENY:
                    self.state = self.state.model_copy(
                        update={
                            "phase": "GATE_1",
                            "needs_human_approval": True,
                            "error": g1_decision.rationale or "Denied at Gate 1.",
                        }
                    )
                    cp_g1 = self.save_checkpoint()
                    checkpoints_created.append(cp_g1.name)
                    return RunExecutionReport(
                        ticket_id=self.task.ticket_id,
                        task_description=current_prompt,
                        status=RunExecutionStatus.GATE_1_DENIED,
                        final_phase="GATE_1",
                        iterations=self.state.iteration_count,
                        checkpoints_created=checkpoints_created,
                        refined_plan=self.state.plan,
                        test_files=self.state.test_files,
                        code_changes_count=len(self.state.code_changes),
                        audit_passed=False,
                        is_simulated=is_simulated,
                        warnings=warnings,
                        duration_seconds=round(time.perf_counter() - t0, 4),
                        dry_run=dry_run,
                        details=details,
                    )

                if g1_decision.action == HumanGateAction.REPROMPT:
                    if reprompt_count >= max_reprompts:
                        self.state = self.state.model_copy(
                            update={
                                "phase": "GATE_1",
                                "needs_human_approval": True,
                                "error": f"Gate 1 reprompt limit ({max_reprompts}) exceeded.",
                            }
                        )
                        return RunExecutionReport(
                            ticket_id=self.task.ticket_id,
                            task_description=current_prompt,
                            status=RunExecutionStatus.GATE_REPROMPT_LIMIT,
                            final_phase="GATE_1",
                            iterations=self.state.iteration_count,
                            checkpoints_created=checkpoints_created,
                            refined_plan=self.state.plan,
                            test_files=self.state.test_files,
                            code_changes_count=len(self.state.code_changes),
                            audit_passed=False,
                            is_simulated=is_simulated,
                            warnings=warnings,
                            duration_seconds=round(time.perf_counter() - t0, 4),
                            dry_run=dry_run,
                            details=details,
                        )
                    reprompt_count += 1
                    if g1_decision.new_prompt.strip():
                        current_prompt = g1_decision.new_prompt.strip()
                    continue

                # Fase 2: Shift-Left TDD com Surgical Test Runner
                surgical_runner = SurgicalTestRunner(root_path=self.workspace_path)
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
                    test_target = f"tests/test_{self.task.ticket_id.lower().replace('-', '_')}.py"

                self.step_tdd(test_target, dry_run=dry_run or no_executor)
                if affected_tests:
                    merged_tests = list(dict.fromkeys([*self.state.test_files, *affected_tests]))
                    self.state = self.state.model_copy(update={"test_files": merged_tests})
                cp2 = self.save_checkpoint()
                checkpoints_created.append(cp2.name)

                # Fase 3: ImplementaÃ§Ã£o CirÃºrgica (Executor PlugÃ¡vel ou Pipeline AST DeterminÃ­stico)
                code_target = (
                    spec.affected_modules[0]
                    if spec.affected_modules
                    else f"src/{self.task.ticket_id.lower().replace('-', '_')}.py"
                )
                audit_attempts = 0
                while True:
                    audit_attempts += 1
                    self._run_implement_phase(
                        code_target=code_target,
                        spec=spec,
                        dry_run=dry_run or no_executor,
                        code_executor=code_executor,
                        details=details,
                    )

                    probes_ok = True
                    probes: list[HardeningProbe] = [
                        hardening.probe
                        for hardening in (
                            dialectical_res.transcendence.hardenings
                            if dialectical_res.transcendence
                            else []
                        )
                        if hardening.probe is not None
                    ]
                    if probes:
                        if not is_simulated:
                            from corporate_engineer.orchestrator.adversarial import ProbeRunner

                            probes = ProbeRunner(self.workspace_path).run_many(probes)
                            if any(probe.probe_target for probe in probes):
                                probes_ok = self._probes_all_green(probes)
                        details["hardening_probes"] = [probe.model_dump() for probe in probes]

                    cp3 = self.save_checkpoint()
                    checkpoints_created.append(cp3.name)

                    # Fase 4: PortÃ£o de Qualidade & Auditoria Estrita
                    secret_scan = self.quality_runner.run_secret_scan()
                    details["secret_scan"] = secret_scan
                    secret_ok = bool(secret_scan.get("passed", False))
                    audit_passed = secret_ok

                    wiring_audit = self.quality_runner.run_wiring_audit()
                    details["wiring_audit"] = wiring_audit
                    wiring_ok = bool(wiring_audit.get("passed", False))
                    if strict_audit and not wiring_ok:
                        audit_passed = False

                    test_run_details: dict[str, Any] = {}
                    if strict_audit and audit_passed:
                        test_res = self.quality_runner.run_tests()
                        test_run_details = test_res
                        audit_passed = bool(test_res.get("passed", False))
                    details["test_run"] = test_run_details

                    evaluator = SemanticCodeEvaluator(workspace_root=self.workspace_path)
                    eval_report = evaluator.evaluate()
                    details["semantic_evaluation"] = eval_report.model_dump()
                    if strict_audit and not eval_report.passed_gate:
                        audit_passed = False

                    if not probes_ok:
                        audit_passed = False
                        warnings.append(
                            "Executable hardening probes are not GREEN; AUDIT failed (IMP-0066)."
                        )

                    self.step_audit(audit_passed)
                    details["phase_history"] = list(self.state.phase_history)
                    cp4 = self.save_checkpoint()
                    checkpoints_created.append(cp4.name)

                    if no_executor:
                        return RunExecutionReport(
                            ticket_id=self.task.ticket_id,
                            task_description=current_prompt,
                            status=RunExecutionStatus.SIMULATED_NO_EXECUTOR,
                            final_phase="AUDIT",
                            iterations=self.state.iteration_count,
                            checkpoints_created=checkpoints_created,
                            refined_plan=self.state.plan,
                            test_files=self.state.test_files,
                            code_changes_count=len(self.state.code_changes),
                            audit_passed=False,
                            is_simulated=is_simulated,
                            warnings=warnings,
                            duration_seconds=round(time.perf_counter() - t0, 4),
                            dry_run=dry_run,
                            details=details,
                        )

                    next_phase, terminal_status = self._resolve_audit_outcome(
                        audit_passed, audit_attempts
                    )
                    if terminal_status is not None:
                        self.state = self.state.model_copy(
                            update={
                                "phase": "AUDIT",
                                "error": f"AUDIT failed after {audit_attempts} attempt(s).",
                            }
                        )
                        return RunExecutionReport(
                            ticket_id=self.task.ticket_id,
                            task_description=current_prompt,
                            status=terminal_status,
                            final_phase="AUDIT",
                            iterations=self.state.iteration_count,
                            checkpoints_created=checkpoints_created,
                            refined_plan=self.state.plan,
                            test_files=self.state.test_files,
                            code_changes_count=len(self.state.code_changes),
                            audit_passed=False,
                            is_simulated=is_simulated,
                            warnings=warnings,
                            duration_seconds=round(time.perf_counter() - t0, 4),
                            dry_run=dry_run,
                            details=details,
                        )
                    if next_phase == "DELIVER":
                        break
                    warnings.append(f"AUDIT attempt {audit_attempts} failed; retrying IMPLEMENT.")
                    self.state = self.state.model_copy(update={"phase": "IMPLEMENT"})

                # GATE 2 automÃ¡tico (Advisor + Mentor) somente apÃ³s auditoria aprovada.
                PhaseEventRecorder.record(GATE_2, ENGINE_AUDIT)
                g2_advisory = self.step_gate_2(
                    topic=current_prompt,
                    audit_passed=audit_passed,
                    risk_level=getattr(anticipation_plan, "risk_level", "MEDIUM"),
                    target_files=list(anticipation_plan.blast_radius_estimate),
                    secret_scan_passed=secret_ok,
                    wiring_passed=wiring_ok,
                )
                details["gate_2_advisory"] = g2_advisory.model_dump()
                g2_decision = self._evaluate_gate_handler(
                    g2_advisory,
                    gate_handler,
                    warnings,
                    allow_auto_approve=auto_approve_gates,
                )
                details["gate_history"] = [d.model_dump() for d in self.state.gate_history]

                if g2_decision.action == HumanGateAction.DENY:
                    self.state = self.state.model_copy(
                        update={
                            "phase": "GATE_2",
                            "needs_human_approval": True,
                            "error": g2_decision.rationale or "Denied at Gate 2.",
                        }
                    )
                    cp_g2 = self.save_checkpoint()
                    checkpoints_created.append(cp_g2.name)
                    return RunExecutionReport(
                        ticket_id=self.task.ticket_id,
                        task_description=current_prompt,
                        status=RunExecutionStatus.GATE_2_DENIED,
                        final_phase="GATE_2",
                        iterations=self.state.iteration_count,
                        checkpoints_created=checkpoints_created,
                        refined_plan=self.state.plan,
                        test_files=self.state.test_files,
                        code_changes_count=len(self.state.code_changes),
                        audit_passed=False,
                        is_simulated=is_simulated,
                        warnings=warnings,
                        duration_seconds=round(time.perf_counter() - t0, 4),
                        dry_run=dry_run,
                        details=details,
                    )

                if g2_decision.action == HumanGateAction.REPROMPT:
                    if reprompt_count >= max_reprompts:
                        self.state = self.state.model_copy(
                            update={
                                "phase": "GATE_2",
                                "needs_human_approval": True,
                                "error": f"Gate 2 reprompt limit ({max_reprompts}) exceeded.",
                            }
                        )
                        return RunExecutionReport(
                            ticket_id=self.task.ticket_id,
                            task_description=current_prompt,
                            status=RunExecutionStatus.GATE_REPROMPT_LIMIT,
                            final_phase="GATE_2",
                            iterations=self.state.iteration_count,
                            checkpoints_created=checkpoints_created,
                            refined_plan=self.state.plan,
                            test_files=self.state.test_files,
                            code_changes_count=len(self.state.code_changes),
                            audit_passed=False,
                            is_simulated=is_simulated,
                            warnings=warnings,
                            duration_seconds=round(time.perf_counter() - t0, 4),
                            dry_run=dry_run,
                            details=details,
                        )
                    reprompt_count += 1
                    if g2_decision.new_prompt.strip():
                        current_prompt = g2_decision.new_prompt.strip()
                    continue

                break

            t1 = time.perf_counter()
            duration = round(t1 - t0, 4)

            # Fase 5: Entrega (DELIVER)
            if auto_deliver:
                self.state = self.state.model_copy(update={"needs_human_approval": False})

            import corporate_engineer.git_utils

            pr_url: str | None = None
            pr_result: dict[str, Any] | None = None
            delivery: dict[str, Any] = {"auth": "skipped", "pr_created": False}
            wants_delivery = create_pr and not dry_run and auto_deliver

            # Auth preflight runs BEFORE the push so automatic delivery never
            # pushes a branch it cannot open a PR for. Existing gh sessions
            # (keyring) are reused; the browser OAuth flow needs explicit consent.
            if wants_delivery:
                try:
                    delivery["auth"] = corporate_engineer.git_utils.ensure_github_auth(
                        self.workspace_path, allow_web_login=allow_web_auth
                    )
                except Exception as exc:  # noqa: BLE001
                    delivery["auth"] = "none"
                    delivery["reason"] = f"auth error: {exc}"
                if delivery["auth"] == "none":
                    warnings.append(
                        "GitHub auth unavailable: run `gh auth login` or pass --allow-web-auth."
                    )

            auth_ok = delivery["auth"] != "none"
            try:
                raw_pr_result = corporate_engineer.git_utils.generate_pr_url(
                    repo_path=self.workspace_path,
                    ensure_pushed=not dry_run and auth_ok,
                )
                if isinstance(raw_pr_result, dict):
                    pr_result = raw_pr_result
                    raw_url = pr_result.get("url")
                    pr_url = str(raw_url) if raw_url else None
                    if not pr_url:
                        warnings.append("generate_pr_url returned no PR URL; pr_url set to None.")
                elif isinstance(raw_pr_result, str) and raw_pr_result.strip():
                    pr_url = raw_pr_result.strip()
                else:
                    warnings.append("generate_pr_url returned empty result; pr_url set to None.")
            except Exception as exc:  # noqa: BLE001
                pr_url = None
                warnings.append(f"Failed to generate PR URL during DELIVER: {exc}")

            if wants_delivery and auth_ok:
                try:
                    branch = corporate_engineer.git_utils.get_current_branch(self.workspace_path)
                    pr_doc = corporate_engineer.git_utils.find_pr_document(
                        self.workspace_path, branch
                    )
                    title = pr_result.get("title") if pr_result else None
                    created = corporate_engineer.git_utils.create_pull_request(
                        repo_path=self.workspace_path,
                        base="main",
                        branch=branch,
                        title=str(title) if title else None,
                        body_file=pr_doc if pr_doc else None,
                    )
                    delivery.update(created)
                    if created.get("url"):
                        pr_url = str(created["url"])
                    else:
                        warnings.append(f"PR not created: {created.get('reason')}")
                except Exception as exc:  # noqa: BLE001
                    delivery["reason"] = f"delivery error: {exc}"
                    warnings.append(f"Automatic delivery failed: {exc}")

            details["delivery"] = delivery
            details["pr_url"] = pr_url

            final_status = (
                RunExecutionStatus.DRY_RUN_SIMULATED if dry_run else RunExecutionStatus.SUCCESS
            )
            final_phase = (
                "AUDIT" if is_simulated and self.state.phase == "DELIVER" else self.state.phase
            )
            return RunExecutionReport(
                ticket_id=self.task.ticket_id,
                task_description=current_prompt,
                status=final_status,
                final_phase=final_phase,
                iterations=self.state.iteration_count,
                checkpoints_created=checkpoints_created,
                refined_plan=self.state.plan,
                test_files=self.state.test_files,
                code_changes_count=len(self.state.code_changes),
                audit_passed=True,
                is_simulated=is_simulated,
                warnings=warnings,
                duration_seconds=duration,
                dry_run=dry_run,
                details=details,
            )

    def get_trace_report(self) -> TraceReport:
        """Export OpenTelemetry trace report from the internal tracer."""
        return self.tracer.export_trace()

    def save_checkpoint(self, checkpoint_path: Path | str | None = None) -> Path:
        """Persist current graph state to a JSON checkpoint."""
        if checkpoint_path is None:
            ckpt_dir = Path(self.task.workspace_path) / ".checkpoints"
            ckpt_dir.mkdir(parents=True, exist_ok=True)
            filename = (
                f"cp_{self.task.ticket_id}_{self.state.phase}_{self.state.iteration_count}.json"
            )
            dest = ckpt_dir / filename
        else:
            dest = Path(checkpoint_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(self.state.model_dump_json(indent=2), encoding="utf-8")
        return dest

    @classmethod
    def load_checkpoint(cls, checkpoint_path: Path | str) -> "AutonomousEngineeringGraph":
        """Reconstitute an AutonomousEngineeringGraph instance from a saved checkpoint."""
        path = Path(checkpoint_path)
        content = path.read_text(encoding="utf-8")
        state = AgentState.model_validate_json(content)
        graph = cls(task=state.task)
        graph.state = state
        return graph

    def rollback_to_checkpoint(self, checkpoint_path: Path | str) -> AgentState:
        """Revert the graph state to the snapshot stored in the given checkpoint."""
        path = Path(checkpoint_path)
        content = path.read_text(encoding="utf-8")
        self.state = AgentState.model_validate_json(content)
        return self.state

    @classmethod
    def list_checkpoints(cls, workspace_path: Path | str) -> list[dict[str, Any]]:
        """List all checkpoint files in the workspace with metadata."""
        ckpt_dir = Path(workspace_path) / ".checkpoints"
        if not ckpt_dir.exists():
            return []
        checkpoints: list[dict[str, Any]] = []
        for file in sorted(ckpt_dir.glob("*.json")):
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
                checkpoints.append(
                    {
                        "filename": file.name,
                        "path": str(file.resolve()),
                        "ticket_id": data.get("task", {}).get("ticket_id"),
                        "phase": data.get("phase"),
                        "iteration_count": data.get("iteration_count"),
                        "mtime": file.stat().st_mtime,
                    }
                )
            except (json.JSONDecodeError, OSError):
                checkpoints.append(
                    {
                        "filename": file.name,
                        "path": str(file.resolve()),
                        "mtime": file.stat().st_mtime,
                    }
                )
        return checkpoints

    def execute_parallel_tasks(
        self, tasks: dict[str, Callable[[], Any]], max_workers: int = 4
    ) -> dict[str, NodeExecutionResult]:
        """Execute independent stage tasks in parallel with error isolation and timing metrics."""
        results: dict[str, NodeExecutionResult] = {}

        def _runner(name: str, fn: Callable[[], Any]) -> NodeExecutionResult:
            t0 = time.perf_counter()
            try:
                with self.tracer.span(f"dag.parallel.{name}"):
                    out = fn()
                t1 = time.perf_counter()
                return NodeExecutionResult(
                    node_name=name, success=True, result=out, duration_seconds=round(t1 - t0, 4)
                )
            except Exception as exc:  # noqa: BLE001
                t1 = time.perf_counter()
                return NodeExecutionResult(
                    node_name=name,
                    success=False,
                    error=str(exc),
                    duration_seconds=round(t1 - t0, 4),
                )

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_name = {
                executor.submit(_runner, name, fn): name for name, fn in tasks.items()
            }
            for future in concurrent.futures.as_completed(future_to_name):
                node_res = future.result()
                results[node_res.node_name] = node_res
        return results

    @classmethod
    def fsm_to_mermaid(cls, highlight_phase: str | None = None) -> str:
        """Export the full FSM lifecycle and transitions as a Mermaid flowchart TD diagram."""
        lines = [
            "flowchart TD",
            '    PLANNING["1. PLANNING"] -->|step_plan| RED_TEAM["1.5 RED_TEAM"]',
            '    RED_TEAM -->|step_red_team| TRANSCENDENCE["1.6 TRANSCENDENCE"]',
            '    TRANSCENDENCE -->|step_transcend| REVERIFY["1.7 REVERIFY"]',
            '    REVERIFY -->|step_reverify(VERIFIED)| TDD["2. TDD"]',
            "    REVERIFY -->|step_reverify(HARDEN_REQUIRED)| TRANSCENDENCE",
            '    TDD -->|step_tdd| IMPLEMENT["3. IMPLEMENT"]',
            '    IMPLEMENT -->|step_implement| AUDIT["4. AUDIT"]',
            '    AUDIT -->|step_audit(passed=True)| DELIVER["5. DELIVER"]',
            "    AUDIT -->|step_audit(passed=False)| IMPLEMENT",
        ]
        if highlight_phase:
            phase_clean = highlight_phase.upper()
            lines.append(
                f"    style {phase_clean} fill:#10b981,stroke:#059669,stroke-width:2px,color:#ffffff"
            )
        return "\n".join(lines)

    def to_mermaid(self, highlight_current: bool = False) -> str:
        """Export the current graph lifecycle as Mermaid diagram with optional active state highlighting."""
        highlight = self.state.phase if highlight_current else None
        return self.fsm_to_mermaid(highlight_phase=highlight)

    @classmethod
    def checkpoints_to_mermaid(cls, checkpoints: list[dict[str, Any]]) -> str:
        """Export a list of saved checkpoints as a chronological Mermaid flowchart LR timeline."""
        if not checkpoints:
            return 'flowchart LR\n    EMPTY["(Nenhum checkpoint salvo)"]'
        lines = ["flowchart LR"]
        node_ids: list[str] = []
        for idx, cp in enumerate(checkpoints):
            node_id = f"cp_{idx}"
            node_ids.append(node_id)
            ticket = cp.get("ticket_id") or "N/A"
            filename = cp.get("filename") or f"checkpoint_{idx}"
            phase = cp.get("phase") or "UNKNOWN"
            iter_cnt = cp.get("iteration_count", 0)
            label = f"[{ticket}] {filename}<br/>Phase: {phase} | Iter: {iter_cnt}"
            lines.append(f'    {node_id}["{label}"]')
        for i in range(len(node_ids) - 1):
            lines.append(f"    {node_ids[i]} --> {node_ids[i + 1]}")
        return "\n".join(lines)


class ExecutionGraph(AutonomousEngineeringGraph):
    """Grafo de execuÃ§Ã£o com nÃ³s dinÃ¢micos e inteligÃªncia de decisÃ£o do Sistema 1."""

    def __init__(self, task: TaskInput | None = None) -> None:
        actual_task = task or TaskInput(
            ticket_id="TASK-GRAPH-001", description="DAG Execution Graph", workspace_path="."
        )
        super().__init__(actual_task)
        self.nodes: dict[str, Callable[[], Any]] = {}
        self.dependencies: dict[str, list[str]] = {}
        self._system_one_router: Any = None

    @property
    def router(self) -> Any:
        if self._system_one_router is None:
            from corporate_engineer.system_one.router import SystemOneRouter

            self._system_one_router = SystemOneRouter()
        return self._system_one_router

    def run_bounded(self, max_steps: int = 10) -> list[AgentState]:
        """Execute real graph steps until DELIVER, a terminal error, or the step budget."""
        history: list[AgentState] = []
        for _ in range(max(0, max_steps)):
            state = self.execute_step()
            history.append(state)
            if state.phase == "DELIVER" or state.error:
                break
        return history

    def add_node(
        self, name: str, fn: Callable[[], Any], dependencies: list[str] | None = None
    ) -> None:
        """Registra um nÃ³ no grafo de execuÃ§Ã£o."""
        self.nodes[name] = fn
        self.dependencies[name] = dependencies or []

    def should_skip_node(self, node_name: str, context: str) -> bool:
        """Usa o Sistema 1 para avaliar se o nÃ³ pode ser ignorado."""
        decision = self.router.should_skip_node(node_name=node_name, context=context)
        return bool(decision.decision)

    def triage_failure(
        self, node_name: str, error_message: str, traceback_snippet: str = ""
    ) -> Any:
        """Usa o Sistema 1 para classificar a falha e recomendar polÃ­tica de recuperaÃ§Ã£o."""
        return self.router.triage_failure(
            node_name=node_name, error_message=error_message, traceback_snippet=traceback_snippet
        )
