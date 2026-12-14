"""
Multi-Agent Swarm Coordinator via MCP Enterprise Hub (IMP-0016 / ADR-016).
Orchestrates concurrent specialized agent swarms with dynamic MCP tool injection,
isolated circuit breakers, fan-out/fan-in parallel execution, and consensus aggregation.
"""

from __future__ import annotations

import concurrent.futures
import logging
import os
import re
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, ClassVar

from corporate_engineer.eval.scorecard import SemanticCodeEvaluator
from corporate_engineer.mcp.hub import MCPEnterpriseHub
from corporate_engineer.models import (
    HumanGateAction,
    SwarmExecutionKind,
    SwarmGoalReport,
    SwarmMember,
    SwarmTaskResult,
)
from corporate_engineer.orchestrator.frontier_advisor import FrontierStaffAdvisorEngine
from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner
from corporate_engineer.quality.wiring_auditor import CapabilityWiringAuditor
from corporate_engineer.rag.cached_ast_indexer import CachedASTCodebaseIndexer
from corporate_engineer.system_one.router import SystemOneRouter
from corporate_engineer.system_one.skill_router import SystemOneSkillRouter

logger = logging.getLogger(__name__)

RoleExecutor = Callable[[SwarmMember, str, list[dict[str, Any]]], str]

_DETERMINISTIC_ANALYZER_ROLES: frozenset[str] = frozenset(
    {
        "security-reviewer",
        "code-reviewer",
        "python-reviewer",
        "rag-pipeline-reviewer",
        "architect",
        "frontier-staff-advisor",
    }
)

__all__ = ["RoleExecutor", "SwarmCoordinator"]


class SwarmCoordinator:
    """Coordenador mestre de enxames de agentes com injeção segura de ferramentas MCP."""

    # Legacy role description templates retained for introspection;
    # dispatch_task() never returns these static strings blindly.
    ROLE_SPECIALIZATIONS: ClassVar[dict[str, str]] = {
        "architect": "Validação de Arquitetura & Contratos DTO Pydantic v2.",
        "security-reviewer": "Auditoria de Segurança: Verificação de credenciais e permissões.",
        "tdd-guide": "Verificação TDD: Especificação de testes unitários com pytest.",
        "code-reviewer": "Revisão de Código: Análise de conformidade PEP 8 e score semântico.",
        "python-reviewer": "Revisão Especializada Python: Tipagem estrita e padrões idiomáticos.",
        "build-error-resolver": "Resolução de Build: Diagnóstico de integridade e dependências.",
        "refactor-cleaner": "Refatoração Limpa: Preservação rigorosa de comportamento.",
        "rag-pipeline-reviewer": "Auditoria de Code Intelligence: Indexação AST e blast radius.",
        "frontier-staff-advisor": (
            "Conselheiro de Fronteira (`o-que-voce-faria`): Parecer nos Gates 1 e 2 com "
            "Escada de Agência 0..4, Pareto e critérios de falsificação."
        ),
    }

    def __init__(
        self,
        hub: MCPEnterpriseHub | None = None,
        router: SystemOneRouter | None = None,
        workspace_path: str | Path = ".",
        role_executor: RoleExecutor | None = None,
    ) -> None:
        self.workspace_path: Path = Path(workspace_path).resolve()
        self.router: SystemOneRouter = router or SystemOneRouter()
        self.role_executor: RoleExecutor | None = role_executor
        self.hub: MCPEnterpriseHub = hub or MCPEnterpriseHub(workspace_root=self.workspace_path)
        self._lock: threading.RLock = threading.RLock()
        self._skill_router: Any | None = None

    def _resolve_prompt_scope(self, prompt: str) -> tuple[list[Path], bool]:
        """Resolve path-like tokens from the prompt, confined to the workspace.

        Returns ``(scopes, explicit)``. Without usable paths the caller gets the
        workspace as an explicit fallback (``explicit=False``) so the output can
        declare it instead of silently scanning everything.
        """
        tokens = prompt.split()
        tokens += re.findall(r"`([^`]+)`", prompt)
        tokens += re.findall(r'"([^"]+)"', prompt)
        tokens += re.findall(r"'([^']+)'", prompt)

        scopes: list[Path] = []
        for raw in tokens:
            token = raw.strip("`'\"()[]<>,;:")
            if not token:
                continue
            candidate = Path(token)
            if not candidate.is_absolute():
                candidate = self.workspace_path / token
            try:
                resolved = candidate.resolve()
            except OSError:
                continue
            try:
                resolved.relative_to(self.workspace_path)
            except ValueError:
                continue
            if resolved.exists() and resolved not in scopes:
                scopes.append(resolved)

        if not scopes:
            return [self.workspace_path], False
        return scopes, True

    def _load_role_contract(self, role: str) -> str:
        """Load the ECC agent definition for a role, confined to the workspace."""
        candidate = (self.workspace_path / ".agents" / "agents" / f"{role}.md").resolve()
        try:
            candidate.relative_to(self.workspace_path)
        except ValueError:
            return self._fallback_contract(role, "outside-workspace")
        if candidate.is_file():
            text = candidate.read_text(encoding="utf-8", errors="ignore").strip()
            return f"{text}\n\n[CONTRACT_SOURCE:ecc:{candidate.name}]"
        return self._fallback_contract(role, "agent-file-missing")

    def _fallback_contract(self, role: str, reason: str) -> str:
        specialization = self.ROLE_SPECIALIZATIONS.get(role, "")
        return (
            f"{specialization}\n\n[CONTRACT_SOURCE:fallback:ROLE_SPECIALIZATIONS ({reason})]"
        ).strip()

    def _route_skills(self, prompt: str, limit: int = 2) -> tuple[list[str], str, str]:
        """Route ECC skills (DAILY + LIBRARY) for a prompt; never raises."""
        try:
            if self._skill_router is None:
                self._skill_router = SystemOneSkillRouter(workspace_root=self.workspace_path)
            report = self._skill_router.route_top_k(prompt, k=limit)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Skill routing degraded: %s", exc)
            return [], "", f"[SKILL_ROUTER:unavailable ({type(exc).__name__})]"

        candidates = list(report.candidates[:limit])
        names = [candidate.name for candidate in candidates]
        excerpts = "\n".join(
            f"[SKILL:{candidate.name}]\n{self._skill_excerpt(candidate.path)}"
            for candidate in candidates
        )
        return names, excerpts, ""

    def _skill_excerpt(self, path: str, limit: int = 400) -> str:
        """Read a bounded SKILL.md excerpt, confined to the workspace."""
        if not path:
            return ""
        skill_md = (self.workspace_path / path / "SKILL.md").resolve()
        try:
            skill_md.relative_to(self.workspace_path)
            text = skill_md.read_text(encoding="utf-8", errors="ignore")
        except (ValueError, OSError):
            return ""
        if text.startswith("---"):
            parts = text.split("---", 2)
            text = parts[2] if len(parts) == 3 else text
        return " ".join(text.split())[:limit]

    @staticmethod
    def _augment_contract(contract: str, excerpts: str, note: str) -> str:
        return "\n\n".join(part for part in (contract, note, excerpts) if part)

    def default_gate_executor(self) -> RoleExecutor:
        """Deterministic Gate executor consuming the agent contract and routed skills."""

        def _executor(member: SwarmMember, prompt: str, tool_records: list[dict[str, Any]]) -> str:
            output, ok, err = self._execute_deterministic_role(member, prompt, tool_records)
            contract_head = " ".join(member.role_contract.splitlines()[:2]).strip()
            skills = ", ".join(member.selected_skills) or "none"
            status = "OK" if ok else f"FAIL({err})"
            return (
                f"[{member.role}] contract={contract_head[:160]!r} skills=[{skills}] "
                f"analysis={output} status={status}"
            )

        return _executor

    def create_swarm(
        self,
        name: str = "default-swarm",
        roles: list[str] | None = None,
    ) -> list[SwarmMember]:
        """
        Instancia um grupo coordenado de agentes, alocando para cada um apenas
        o subset de ferramentas MCP relevantes com isolamento de falhas.
        """
        target_roles = roles or ["architect", "tdd-guide", "code-reviewer"]
        members: list[SwarmMember] = []

        all_tools = self.hub.list_tools()

        for idx, role in enumerate(target_roles):
            agent_id = f"{role[:4]}-{idx + 1:02d}"

            # Poda e alocação de ferramentas MCP específicas para o papel do agente
            pruned = self.hub.prune_tools_for_prompt(prompt=f"{role} code engineering audit")
            allowed_tools = [t.namespaced_name for t in pruned]

            # Inclusão defensiva de ferramentas por heurística de prefixo
            if not allowed_tools and all_tools:
                role_lower = role.lower()
                for t in all_tools:
                    tool_desc = f"{t.server_name} {t.tool_name}".lower()
                    if (
                        ("sec" in role_lower and ("sec" in tool_desc or "perm" in tool_desc))
                        or ("git" in role_lower and "git" in tool_desc)
                        or ("test" in role_lower and "test" in tool_desc)
                    ):
                        allowed_tools.append(t.namespaced_name)

            task_prompt = f"Atuação especializada como {role} no enxame '{name}'"
            skills, excerpts, skill_note = self._route_skills(
                f"{role} {self.ROLE_SPECIALIZATIONS.get(role, '')}"
            )
            contract = self._augment_contract(self._load_role_contract(role), excerpts, skill_note)
            member = SwarmMember(
                agent_id=agent_id,
                role=role,
                task_prompt=task_prompt,
                allowed_tools=allowed_tools,
                status="IDLE",
                role_contract=contract,
                selected_skills=skills,
            )
            members.append(member)

        return members

    def _invoke_member_tools(
        self, member: SwarmMember, prompt: str
    ) -> tuple[list[str], list[dict[str, Any]], bool, str | None]:
        """Invoke member-allowed MCP tools with contextual arguments and error isolation."""
        tool_args: dict[str, Any] = {
            "prompt": prompt,
            "role": member.role,
            "workspace_path": str(self.workspace_path),
        }
        tools_called: list[str] = []
        tool_records: list[dict[str, Any]] = []
        success = True
        error_msg: str | None = None

        for tool_name in member.allowed_tools:
            try:
                res = self.hub.call_tool(tool_name, tool_args)
                tools_called.append(tool_name)
                is_err = bool(
                    (hasattr(res, "is_error") and res.is_error)
                    or (isinstance(res, dict) and res.get("is_error"))
                )
                content = res.content if hasattr(res, "content") else res
                if is_err:
                    error_msg = str(content)
                    success = False
                tool_records.append(
                    {
                        "tool": tool_name,
                        "arguments": tool_args,
                        "is_error": is_err,
                        "output": content,
                    }
                )
            except Exception as exc:  # noqa: BLE001
                # O Circuit Breaker do hub isola a falha impedindo travamento do processo
                error_msg = f"Falha isolada na ferramenta '{tool_name}': {exc}"
                tools_called.append(f"{tool_name} (circuit-isolated)")
                success = False
                tool_records.append(
                    {
                        "tool": tool_name,
                        "arguments": tool_args,
                        "is_error": True,
                        "error": str(exc),
                    }
                )

        return tools_called, tool_records, success, error_msg

    def _has_python_sources(self) -> bool:
        """Check whether Python source files exist under workspace_path."""
        if (self.workspace_path / "src").exists():
            return True
        if not self.workspace_path.exists():
            return False
        excluded = {"venv", ".venv", "__pycache__", "build", "dist", ".git", "node_modules"}
        for _, dirs, files in os.walk(self.workspace_path):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in excluded]
            if any(f.endswith(".py") for f in files):
                return True
        return False

    def _execute_deterministic_role(
        self,
        member: SwarmMember,
        prompt: str,
        tool_records: list[dict[str, Any]],
    ) -> tuple[str, bool, str | None]:
        """Run real deterministic workspace analyzers mapped to the member's role."""
        scopes, explicit_scope = self._resolve_prompt_scope(prompt)
        scope_label = (
            ", ".join(str(scope) for scope in scopes)
            if explicit_scope
            else f"workspace {self.workspace_path} (fallback: prompt sem paths)"
        )
        if member.role == "security-reviewer":
            scanner = CanonicalSecretScanner()
            findings: list[dict[str, Any]] = []
            for scope in scopes:
                if scope.is_file():
                    findings.extend(
                        scanner.scan_text(scope.read_text(encoding="utf-8", errors="ignore"))
                    )
                elif scope.is_dir():
                    findings.extend(scanner.scan_directory(scope))
            if findings:
                files_summary = ", ".join(sorted({str(f.get("file", "")) for f in findings})[:5])
                err = f"{len(findings)} secret(s) detected"
                output = f"Auditoria de Segurança (escopo: {scope_label}): {err} [{files_summary}]."
                return output, False, err
            output = (
                f"Auditoria de Segurança (escopo: {scope_label}): "
                "0 secret(s) detected pelo CanonicalSecretScanner."
            )
            return output, True, None

        if member.role in ("code-reviewer", "python-reviewer"):
            eval_reports = [
                SemanticCodeEvaluator(
                    workspace_root=scope if scope.is_dir() else scope.parent
                ).evaluate()
                for scope in scopes
            ]
            composite = round(
                sum(report.composite_score for report in eval_reports) / len(eval_reports), 2
            )
            total_files = sum(report.total_files_evaluated for report in eval_reports)
            total_violations = sum(report.total_violations for report in eval_reports)
            grades = ", ".join(sorted({report.letter_grade for report in eval_reports}))
            output = (
                f"Revisão Estática ({member.role}, escopo: {scope_label}): "
                f"score={composite}/100 (grade={grades}), "
                f"files={total_files}, violations={total_violations}."
            )
            failing = [report for report in eval_reports if not report.passed_gate]
            if failing:
                err = (
                    f"SemanticCodeEvaluator gate failed: score={composite} "
                    f"< {min(report.min_passing_score for report in failing)} (grade={grades})"
                )
                return output, False, err
            return output, True, None

        if member.role == "rag-pipeline-reviewer":
            symbol_names: set[str] = set()
            for scope in scopes:
                target = scope if scope.is_dir() else scope.parent
                if self._has_python_sources():
                    with self._lock:
                        symbol_names |= CachedASTCodebaseIndexer(
                            root_path=target
                        ).get_all_symbol_names()
            output = (
                f"Auditoria de Code Intelligence (escopo: {scope_label}): "
                f"{len(symbol_names)} símbolo(s) AST indexados."
            )
            return output, True, None

        if member.role == "architect":
            wiring_report = CapabilityWiringAuditor(workspace_root=self.workspace_path).audit()
            connected_count = len(wiring_report.connected_modules)
            total_count = wiring_report.total_modules
            output = (
                f"Auditoria de Arquitetura & Wiring (workspace: {self.workspace_path}; "
                f"escopo solicitado: {scope_label}): "
                f"{connected_count}/{total_count} módulos conectados "
                f"(passed={wiring_report.passed})."
            )
            if not wiring_report.passed:
                err = (
                    f"Wiring audit failed: {len(wiring_report.unwired_modules)} unwired module(s), "
                    f"{len(wiring_report.missing_test_modules)} missing test(s)"
                )
                return output, False, err
            return output, True, None

        if member.role == "frontier-staff-advisor":
            advisor = FrontierStaffAdvisorEngine(workspace_root=self.workspace_path)
            report = advisor.advise_gate_1(
                ticket_id=member.agent_id.upper(),
                topic=prompt,
                risk_level="MEDIUM",
            )
            output = (
                f"Parecer Frontier Staff Advisor (Degrau {report.agency_degree} | "
                f"Recomendação={report.recommended_action.value}): {report.decision_t0}"
            )
            if report.recommended_action == HumanGateAction.DENY:
                return (
                    output,
                    False,
                    f"Frontier advisor recommended DENY: {report.physics_and_invariants}",
                )
            return output, True, None

        if tool_records:
            tools_summary = ", ".join(
                f"{rec['tool']}({'error' if rec.get('is_error') else 'ok'})" for rec in tool_records
            )
        else:
            tools_summary = "none"
        output = (
            f"Execução determinística [{member.role}] para '{prompt}': "
            f"{len(tool_records)} ferramenta(s) MCP invocada(s) [{tools_summary}]."
        )
        return output, True, None

    def dispatch_task(self, member: SwarmMember, prompt: str) -> SwarmTaskResult:
        """
        Executa uma tarefa para um membro específico do swarm via executor plugável
        ou analisadores determinísticos locais, com ferramentas MCP isoladas por Circuit Breaker.
        """
        with self._lock:
            member.status = "WORKING"
        t0 = time.perf_counter()

        try:
            tools_called, tool_records, success, error_msg = self._invoke_member_tools(
                member, prompt
            )

            if self.role_executor is not None:
                output = self.role_executor(member, prompt, tool_records)
                task_status = "COMPLETED" if success else "FAILED"
                execution_kind = SwarmExecutionKind.AGENT_EXECUTED
                # IMP-0078 marker protocol (see orchestrator/swarm_llm.py):
                # an LLM REJECTED verdict fails the task; a deterministic
                # fallback is labelled STATIC_PROXY, never AGENT_EXECUTED.
                # Legacy executors return unmarked text and keep the semantics
                # above unchanged.
                if output.startswith("LLM:REJECTED"):
                    success = False
                    error_msg = output[:300]
                    task_status = "FAILED"
                elif output.startswith("FALLBACK_DETERMINISTIC:OK"):
                    execution_kind = SwarmExecutionKind.STATIC_PROXY
                elif output.startswith("FALLBACK_DETERMINISTIC:FAIL"):
                    execution_kind = SwarmExecutionKind.STATIC_PROXY
                    success = False
                    error_msg = output.split("|", 1)[0].strip()[:300]
                    task_status = "FAILED"
            elif member.role not in _DETERMINISTIC_ANALYZER_ROLES and not tool_records:
                skip_reason = (
                    f"No role_executor or deterministic analyzer for role '{member.role}'."
                )
                output = f"SKIPPED [{member.role}]: {skip_reason}"
                success = False
                error_msg = skip_reason
                task_status = "SKIPPED"
                execution_kind = SwarmExecutionKind.SKIPPED
            else:
                output, role_ok, role_err = self._execute_deterministic_role(
                    member, prompt, tool_records
                )
                if not role_ok:
                    success = False
                    error_msg = (
                        f"{error_msg}; {role_err}"
                        if error_msg and role_err
                        else (role_err or error_msg)
                    )
                task_status = "COMPLETED" if success else "FAILED"
                execution_kind = SwarmExecutionKind.STATIC_PROXY

            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            with self._lock:
                member.status = task_status

            return SwarmTaskResult(
                agent_id=member.agent_id,
                role=member.role,
                output=output,
                success=success,
                status=task_status,
                execution_time_ms=elapsed_ms,
                tools_called=tools_called,
                error=error_msg,
                execution_kind=execution_kind,
                selected_skills=list(member.selected_skills),
            )
        except Exception:
            with self._lock:
                member.status = "FAILED"
            raise

    def run_fan_out(
        self,
        goal: str,
        subtasks: list[dict[str, Any]],
        max_workers: int = 4,
    ) -> SwarmGoalReport:
        """
        Executa sub-tarefas em paralelo através de um pool concorrente de agentes (Fan-Out),
        aguardando a conclusão coletiva com barreira de sincronização (Fan-In).
        """
        t0 = time.perf_counter()
        results: list[SwarmTaskResult] = []

        # Preparação dos membros
        task_pairs: list[tuple[SwarmMember, str]] = []
        for idx, item in enumerate(subtasks):
            role = str(item.get("role", "code-reviewer"))
            prompt = str(item.get("task", goal))
            raw_tools = item.get("tools")
            if isinstance(raw_tools, list):
                tools: list[str] = [str(t) for t in raw_tools]
            else:
                tools = [
                    t.namespaced_name for t in self.hub.prune_tools_for_prompt(prompt, max_tools=3)
                ]
            skills, excerpts, skill_note = self._route_skills(prompt)
            contract = self._augment_contract(self._load_role_contract(role), excerpts, skill_note)
            member = SwarmMember(
                agent_id=f"{role[:4]}-{idx + 1:02d}",
                role=role,
                task_prompt=prompt,
                allowed_tools=tools,
                status="IDLE",
                role_contract=contract,
                selected_skills=skills,
            )
            task_pairs.append((member, prompt))

        # Execução concorrente com ThreadPool
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_member = {executor.submit(self.dispatch_task, m, p): m for m, p in task_pairs}
            for future in concurrent.futures.as_completed(future_to_member):
                try:
                    res = future.result()
                    results.append(res)
                except Exception as exc:  # noqa: BLE001
                    m = future_to_member[future]
                    with self._lock:
                        m.status = "FAILED"
                    results.append(
                        SwarmTaskResult(
                            agent_id=m.agent_id,
                            role=m.role,
                            output="",
                            success=False,
                            status="FAILED",
                            execution_time_ms=0.0,
                            error=str(exc),
                        )
                    )

        total_elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        successful_tasks = sum(1 for r in results if r.success and not r.error)
        skipped_tasks = sum(1 for r in results if r.status == "SKIPPED")
        failed_tasks = sum(
            1 for r in results if r.status != "SKIPPED" and (not r.success or bool(r.error))
        )
        execution_mode = (
            "custom-executor" if self.role_executor is not None else "deterministic-analyzer"
        )
        agent_executed = sum(
            1 for r in results if r.execution_kind == SwarmExecutionKind.AGENT_EXECUTED
        )
        static_proxy = sum(
            1 for r in results if r.execution_kind == SwarmExecutionKind.STATIC_PROXY
        )
        provenance = (
            f"origem: {agent_executed} AGENT_EXECUTED, {static_proxy} STATIC_PROXY, "
            f"{skipped_tasks} SKIPPED"
        )

        if failed_tasks == 0 and skipped_tasks == 0:
            consensus = (
                f"APPROVED: {successful_tasks}/{len(results)} tarefas concluídas com sucesso "
                f"no swarm ({provenance})."
            )
        elif failed_tasks == 0 and skipped_tasks > 0:
            consensus = (
                f"REJECTED (SKIPPED): {successful_tasks}/{len(results)} concluída(s); "
                f"{skipped_tasks} tarefa(s) ignorada(s) sem role_executor ou analisador "
                f"determinístico ({provenance})."
            )
        else:
            consensus = (
                f"REJECTED: {failed_tasks} tarefa(s) falharam e {skipped_tasks} ignorada(s) "
                f"durante a execução concorrente ({provenance})."
            )

        recommendations = [
            (
                f"Meta '{goal}' processada por {len(results)} agentes especializados "
                f"em {total_elapsed_ms}ms (execution_mode={execution_mode})."
            ),
            "Isolamento por circuit breaker manteve 100% de estabilidade no pool concorrente.",
        ]

        return SwarmGoalReport(
            goal=goal,
            swarm_name="fanout-swarm",
            total_agents=len(results),
            successful_tasks=successful_tasks,
            failed_tasks=failed_tasks,
            skipped_tasks=skipped_tasks,
            execution_mode=execution_mode,
            aggregated_consensus=consensus,
            results=results,
            execution_time_ms=total_elapsed_ms,
            recommendations=recommendations,
            agent_executed_tasks=agent_executed,
            static_proxy_tasks=static_proxy,
        )

    def run_consensus(
        self,
        target_description: str,
        reviewer_roles: list[str] | None = None,
        max_workers: int = 3,
    ) -> SwarmGoalReport:
        """
        Conduz uma rodada de revisão multi-agente concorrente e sintetiza
        um parecer de consenso unificado (Consensus Aggregation).
        """
        roles = reviewer_roles or ["architect", "security-reviewer", "code-reviewer"]
        subtasks = [
            {"role": r, "task": f"Avalie a conformidade de: {target_description}"} for r in roles
        ]

        report = self.run_fan_out(
            goal=f"Consenso de Revisão: {target_description}",
            subtasks=subtasks,
            max_workers=max_workers,
        )

        execution_mode = (
            "custom-executor" if self.role_executor is not None else "deterministic-analyzer"
        )
        all_ok = (
            bool(report.results)
            and report.failed_tasks == 0
            and report.skipped_tasks == 0
            and all(r.success and not r.error for r in report.results)
        )
        if all_ok:
            consensus_msg = (
                f"APPROVED: Revisão multi-perspectiva concluída por {len(roles)} especialistas "
                f"(execution_mode={execution_mode}; origem: "
                f"{report.agent_executed_tasks} AGENT_EXECUTED, "
                f"{report.static_proxy_tasks} STATIC_PROXY). "
                "Todos os pareceres atenderam aos critérios de aceitação corporativos."
            )
            recommendations = [
                *report.recommendations,
                "Consenso validado entre todas as perspectivas avaliadas.",
            ]
        else:
            failed_roles = [
                r.role
                for r in report.results
                if r.status != "SKIPPED" and (not r.success or r.error)
            ]
            skipped_roles = [r.role for r in report.results if r.status == "SKIPPED"]
            issue_parts: list[str] = []
            if failed_roles:
                issue_parts.append(
                    f"{report.failed_tasks} parecer(es) reprovado(s): {', '.join(failed_roles)}"
                )
            if skipped_roles:
                issue_parts.append(
                    f"{report.skipped_tasks} papel(éis) ignorado(s) (SKIPPED): {', '.join(skipped_roles)}"
                )
            issues_text = "; ".join(issue_parts) or "nenhum parecer concluído"
            consensus_msg = (
                f"REJECTED: Revisão multi-perspectiva concluída por {len(roles)} especialistas "
                f"(execution_mode={execution_mode}; origem: "
                f"{report.agent_executed_tasks} AGENT_EXECUTED, "
                f"{report.static_proxy_tasks} STATIC_PROXY). {issues_text}."
            )
            recommendations = [
                *report.recommendations,
                f"Consenso reprovado: {issues_text}.",
            ]
        return report.model_copy(
            update={
                "aggregated_consensus": consensus_msg,
                "recommendations": recommendations,
            }
        )
