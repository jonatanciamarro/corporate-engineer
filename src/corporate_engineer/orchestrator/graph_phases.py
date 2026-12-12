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
            graph._run_implement_phase(
                code_target=code_target,
                spec=spec,
                dry_run=dry_run or no_executor,
                code_executor=code_executor,
                details=details,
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
        self,
        *,
        probes_ok: bool,
        strict_audit: bool,
        details: dict[str, Any],
        warnings: list[str],
    ) -> tuple[bool, bool, bool]:
        """Run the Phase 4 static/runtime audits; returns (audit_passed, secret_ok, wiring_ok)."""
        from corporate_engineer.eval.scorecard import SemanticCodeEvaluator

        graph = self.graph
        secret_scan = graph.quality_runner.run_secret_scan()
        details["secret_scan"] = secret_scan
        secret_ok = bool(secret_scan.get("passed", False))
        audit_passed = secret_ok

        wiring_audit = graph.quality_runner.run_wiring_audit()
        details["wiring_audit"] = wiring_audit
        wiring_ok = bool(wiring_audit.get("passed", False))
        if strict_audit and not wiring_ok:
            audit_passed = False

        test_run_details: dict[str, Any] = {}
        if strict_audit and audit_passed:
            test_res = graph.quality_runner.run_tests()
            test_run_details = test_res
            audit_passed = bool(test_res.get("passed", False))
        details["test_run"] = test_run_details

        evaluator = SemanticCodeEvaluator(workspace_root=graph.workspace_path)
        eval_report = evaluator.evaluate()
        details["semantic_evaluation"] = eval_report.model_dump()
        if strict_audit and not eval_report.passed_gate:
            audit_passed = False

        if not probes_ok:
            audit_passed = False
            warnings.append("Executable hardening probes are not GREEN; AUDIT failed (IMP-0066).")
        return audit_passed, secret_ok, wiring_ok

    # -- Phase 5: DELIVER -------------------------------------------------

    def run_delivery_phase(
        self,
        *,
        current_prompt: str,
        details: dict[str, Any],
        warnings: list[str],
        dry_run: bool,
        auto_deliver: bool,
        create_pr: bool,
        allow_web_auth: bool,
        is_simulated: bool,
        duration: float,
        checkpoints_created: list[str],
    ) -> RunExecutionReport:
        """Run the DELIVER phase (git auth preflight, PR URL, optional PR creation)."""
        if auto_deliver:
            self.graph.state = self.graph.state.model_copy(update={"needs_human_approval": False})

        pr_url, delivery = self._run_git_delivery(
            dry_run=dry_run,
            create_pr=create_pr,
            auto_deliver=auto_deliver,
            allow_web_auth=allow_web_auth,
            warnings=warnings,
        )
        details["delivery"] = delivery
        details["pr_url"] = pr_url

        final_status = (
            RunExecutionStatus.DRY_RUN_SIMULATED if dry_run else RunExecutionStatus.SUCCESS
        )
        final_phase = (
            "AUDIT"
            if is_simulated and self.graph.state.phase == "DELIVER"
            else self.graph.state.phase
        )
        return RunExecutionReport(
            ticket_id=self.graph.task.ticket_id,
            task_description=current_prompt,
            status=final_status,
            final_phase=final_phase,
            iterations=self.graph.state.iteration_count,
            checkpoints_created=checkpoints_created,
            refined_plan=self.graph.state.plan,
            test_files=self.graph.state.test_files,
            code_changes_count=len(self.graph.state.code_changes),
            audit_passed=True,
            is_simulated=is_simulated,
            warnings=warnings,
            duration_seconds=duration,
            dry_run=dry_run,
            details=details,
        )

    def _run_git_delivery(
        self,
        *,
        dry_run: bool,
        create_pr: bool,
        auto_deliver: bool,
        allow_web_auth: bool,
        warnings: list[str],
    ) -> tuple[str | None, dict[str, Any]]:
        """Auth preflight -> PR URL -> optional PR creation, preserving the original order.

        Auth runs BEFORE the push so automatic delivery never pushes a branch it
        cannot open a PR for. Existing gh sessions (keyring) are reused; the
        browser OAuth flow needs explicit consent.
        """
        delivery: dict[str, Any] = {"auth": "skipped", "pr_created": False}
        wants_delivery = create_pr and not dry_run and auto_deliver
        if wants_delivery:
            self._resolve_delivery_auth(delivery, allow_web_auth, warnings)
        auth_ok = delivery["auth"] != "none"
        pr_url, pr_result = self._resolve_pr_url(dry_run, auth_ok, warnings)
        if wants_delivery and auth_ok:
            created_url = self._create_pull_request(pr_result, delivery, warnings)
            if created_url:
                pr_url = created_url
        return pr_url, delivery

    def _resolve_delivery_auth(
        self,
        delivery: dict[str, Any],
        allow_web_auth: bool,
        warnings: list[str],
    ) -> str:
        """Resolve GitHub auth for automatic delivery (never raises)."""
        from corporate_engineer import git_utils

        try:
            auth = git_utils.ensure_github_auth(
                self.graph.workspace_path, allow_web_login=allow_web_auth
            )
        except Exception as exc:  # noqa: BLE001
            delivery["reason"] = f"auth error: {exc}"
            auth = "none"
        delivery["auth"] = auth
        if auth == "none":
            warnings.append(
                "GitHub auth unavailable: run `gh auth login` or pass --allow-web-auth."
            )
        return auth

    def _resolve_pr_url(
        self,
        dry_run: bool,
        auth_ok: bool,
        warnings: list[str],
    ) -> tuple[str | None, dict[str, Any] | None]:
        """Compute the PR URL (pushing first when allowed) and the raw PR result."""
        from corporate_engineer import git_utils

        pr_url: str | None = None
        pr_result: dict[str, Any] | None = None
        try:
            raw_pr_result = git_utils.generate_pr_url(
                repo_path=self.graph.workspace_path,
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
            warnings.append(f"Failed to generate PR URL during DELIVER: {exc}")
        return pr_url, pr_result

    def _create_pull_request(
        self,
        pr_result: dict[str, Any] | None,
        delivery: dict[str, Any],
        warnings: list[str],
    ) -> str | None:
        """Create the PR through gh when delivery is authorized (never raises)."""
        from corporate_engineer import git_utils

        try:
            branch = git_utils.get_current_branch(self.graph.workspace_path)
            pr_doc = git_utils.find_pr_document(self.graph.workspace_path, branch)
            title = pr_result.get("title") if pr_result else None
            created = git_utils.create_pull_request(
                repo_path=self.graph.workspace_path,
                base="main",
                branch=branch,
                title=str(title) if title else None,
                body_file=pr_doc if pr_doc else None,
            )
            delivery.update(created)
            if created.get("url"):
                return str(created["url"])
            warnings.append(f"PR not created: {created.get('reason')}")
        except Exception as exc:  # noqa: BLE001
            delivery["reason"] = f"delivery error: {exc}"
            warnings.append(f"Automatic delivery failed: {exc}")
        return None
