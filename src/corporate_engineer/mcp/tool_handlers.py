"""Domain tool handlers for the MCP server (IMP-0071 / ADR-061).

``CorporateToolHandlers`` is mixed into ``CorporateEngineerMCPServer`` so the
protocol core keeps only JSON-RPC, dispatch, envelope validation and path
confinement while domain handlers stay grouped here.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from corporate_engineer.eval.fixer import ASTSelfHealingFixer
from corporate_engineer.eval.scorecard import SemanticCodeEvaluator
from corporate_engineer.mcp.hub import MCPEnterpriseHub
from corporate_engineer.mcp.tool_specs import ToolHandler
from corporate_engineer.models import MCPNamespacedTool, MCPServerToolSpec
from corporate_engineer.orchestrator.adversarial import (
    AdversarialLoopCoordinator,
    ChaosMatrixExecutor,
)
from corporate_engineer.orchestrator.frontier_advisor import (
    FrontierStaffAdvisorEngine,
    format_advisor_payload,
)
from corporate_engineer.orchestrator.graph import (
    PIPELINE_PHASES,
    PIPELINE_TRANSITIONS,
    AutonomousEngineeringGraph,
)
from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine, format_report_payload
from corporate_engineer.orchestrator.swarm import SwarmCoordinator
from corporate_engineer.orchestrator.sysinit import UniversalSysInitEngine
from corporate_engineer.quality.doctor import EnvironmentDoctor
from corporate_engineer.quality.gate import QualityGateRunner
from corporate_engineer.quality.mutation import scan_mutation_points
from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner
from corporate_engineer.quality.surgical_runner import SurgicalTestRunner
from corporate_engineer.quality.wiring_auditor import CapabilityWiringAuditor
from corporate_engineer.rag.cached_ast_indexer import CachedASTCodebaseIndexer
from corporate_engineer.rag.impact import BlastRadiusAnalyzer
from corporate_engineer.system_one.active_learning import summarize_active_learning
from corporate_engineer.system_one.dataset import SystemOneDatasetGenerator
from corporate_engineer.system_one.repo_extractor import RepoDatasetExtractor
from corporate_engineer.system_one.skill_router import SystemOneSkillRouter

_EXCLUDED_AST_DIRS: frozenset[str] = frozenset(
    {
        "venv",
        ".venv",
        "__pycache__",
        "build",
        "dist",
        ".git",
        "node_modules",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
    }
)


class _ToolHandlerBase:
    """Shared contract of the MCP tool handler mixins (IMP-0071)."""

    server_name: str
    workspace_root: Path
    _tool_catalog: dict[str, tuple[MCPServerToolSpec, ToolHandler]]

    def _resolve_safe_path(self, raw_path: str | None, default_subpath: str = ".") -> Path:
        raise NotImplementedError("provided by CorporateEngineerMCPServer")

    def _to_rel_posix(self, path: Path) -> str:
        raise NotImplementedError("provided by CorporateEngineerMCPServer")


class _QualityToolHandlers(_ToolHandlerBase):
    """QualityGate and audit tool handlers (IMP-0071)."""

    def _tool_audit_wiring(self, args: dict[str, Any]) -> dict[str, Any]:
        """Execute CapabilityWiringAuditor across the confined workspace."""
        raw_ws = args.get("workspace_path")
        safe_ws = (
            self._resolve_safe_path(str(raw_ws), default_subpath=".")
            if raw_ws is not None
            else self.workspace_root
        )
        report = CapabilityWiringAuditor(workspace_root=safe_ws).audit()
        return report.model_dump()

    def _tool_secret_scan(self, args: dict[str, Any]) -> dict[str, Any]:
        """Execute CanonicalSecretScanner returning masked findings only."""
        raw_target = args.get("target_path", ".")
        safe_target = self._resolve_safe_path(str(raw_target), default_subpath=".")
        if not safe_target.exists():
            raise FileNotFoundError(f"Target path does not exist: {raw_target}")

        scanner = CanonicalSecretScanner()
        if safe_target.is_file():
            findings = scanner.scan_file(safe_target)
            rel_file = self._to_rel_posix(safe_target)
            for item in findings:
                item["file"] = rel_file
        else:
            findings = scanner.scan_directory(safe_target)

        payload: dict[str, Any] = {
            "target_path": self._to_rel_posix(safe_target),
            "passed": len(findings) == 0,
            "total_findings": len(findings),
            "findings": findings,
        }
        return payload

    def _tool_surgical_tests_plan(self, args: dict[str, Any]) -> dict[str, Any]:
        """Compute affected surgical tests in dry_run mode."""
        base_branch = str(args.get("base_branch", "main"))
        max_depth = int(args.get("max_depth", 3))
        fallback_all = bool(args.get("fallback_all", False))
        raw_changed = args.get("changed_files")

        normalized_changed: list[str] | None = None
        if raw_changed is not None:
            if not isinstance(raw_changed, list):
                raise ValueError("'changed_files' must be a list of relative file paths.")
            normalized_changed = [
                self._to_rel_posix(self._resolve_safe_path(str(item))) for item in raw_changed
            ]

        runner = SurgicalTestRunner(root_path=self.workspace_root)
        report = runner.run(
            base_branch=base_branch,
            max_depth=max_depth,
            dry_run=True,
            changed_files=normalized_changed,
            fallback_all=fallback_all,
        )
        return report.model_dump()

    def _tool_env_doctor(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run read-only EnvironmentDoctor probe diagnostics without mutating host/venv."""
        use_cache = bool(args.get("use_cache", True))
        doctor = EnvironmentDoctor(workspace_root=self.workspace_root)
        report = doctor.run(fix=False, use_cache=use_cache)
        return report.model_dump()

    def _tool_quality_gate(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run the fast quality gate (secret scan + wiring/reachability) read-only."""
        runner = QualityGateRunner(project_root=self.workspace_root)
        payload: dict[str, Any] = {"passed": True}
        if bool(args.get("include_secret_scan", True)):
            secret_res = runner.run_secret_scan()
            payload["secret_scan"] = secret_res
            payload["passed"] = payload["passed"] and bool(secret_res.get("passed", False))
        if bool(args.get("include_wiring", True)):
            wiring_res = runner.run_wiring_audit(strict_reachability=False)
            payload["wiring"] = wiring_res
            payload["passed"] = payload["passed"] and bool(wiring_res.get("passed", False))
        return payload

    def _tool_hook_quality_gate(self, args: dict[str, Any]) -> dict[str, Any]:
        """Fast quality gate as Claude Code hook JSON (for an mcp_tool handler).

        ``{}`` means no decision (the gate passed); ``decision: block`` keeps
        the agent working at Stop when the gate fails.
        """
        payload = self._tool_quality_gate(args)
        if payload.get("passed"):
            return {}
        problems: list[str] = []
        secret_scan = payload.get("secret_scan") or {}
        if not secret_scan.get("passed", True):
            problems.append(
                f"secret_scan failed ({len(secret_scan.get('violations') or [])} finding(s))"
            )
        wiring = payload.get("wiring") or {}
        if not wiring.get("passed", True):
            problems.append("wiring audit failed")
        reason = ", ".join(problems) or "unknown gate failure"
        return {
            "decision": "block",
            "reason": (
                f"Corp-Pipeline quality gate failed: {reason}. "
                "Fix the findings before ending the turn."
            ),
        }

    def _tool_mutation_plan(self, args: dict[str, Any]) -> dict[str, Any]:
        """List AST mutation points for a workspace file without modifying it."""
        raw_target = args.get("target_path")
        if not isinstance(raw_target, str) or not raw_target.strip():
            raise ValueError("mutation_plan requires a 'target_path' relative to the workspace.")
        safe_target = self._resolve_safe_path(raw_target.strip())
        if not safe_target.is_file():
            raise FileNotFoundError(f"Target path is not a file inside the workspace: {raw_target}")

        source = safe_target.read_text(encoding="utf-8", errors="ignore")
        points = scan_mutation_points(source)
        rel_posix = self._to_rel_posix(safe_target)
        return {
            "target_path": rel_posix,
            "total_points": len(points),
            "files": [
                {
                    "file": rel_posix,
                    "points": [asdict(point) for point in points],
                }
            ],
        }

    def _tool_reality_audit(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run the anti-theater reality audit strictly in read-only mode."""
        from corporate_engineer.quality.reality_auditor import RealityAuditEngine

        raw_workspace = args.get("workspace_path", ".")
        safe_workspace = self._resolve_safe_path(
            str(raw_workspace) if raw_workspace is not None else ".",
            default_subpath=".",
        )
        return RealityAuditEngine(workspace_root=safe_workspace).run().model_dump()

    def _tool_phase_contract(self, args: dict[str, Any]) -> dict[str, Any]:
        """Audit the phase-order contract read-only (no checkpoints, no mutations)."""
        from corporate_engineer.quality.phase_contract import PhaseContractAuditor

        raw_workspace = args.get("workspace_path", ".")
        safe_workspace = self._resolve_safe_path(
            str(raw_workspace) if raw_workspace is not None else ".",
            default_subpath=".",
        )
        return PhaseContractAuditor(workspace_root=safe_workspace).run_gate_probe().model_dump()

    def _tool_structure_audit(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run the structural budget audit read-only inside the confined workspace."""
        from corporate_engineer.quality.structural_budget import StructuralBudgetAuditor

        raw_workspace = args.get("workspace_path", ".")
        safe_workspace = self._resolve_safe_path(
            str(raw_workspace) if raw_workspace is not None else ".",
            default_subpath=".",
        )
        return StructuralBudgetAuditor(workspace_root=safe_workspace).run().model_dump()

    def _tool_contracts_audit(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run governance contracts read-only inside the confined workspace."""
        from corporate_engineer.quality.contract_enforcer import ContractEnforcer

        raw_workspace = args.get("workspace_path", ".")
        safe_workspace = self._resolve_safe_path(
            str(raw_workspace) if raw_workspace is not None else ".",
            default_subpath=".",
        )
        scope = str(args.get("scope", "all")).strip() or "all"
        return ContractEnforcer(workspace_root=safe_workspace).audit(scope=scope).model_dump()


class _OrchestratorToolHandlers(_ToolHandlerBase):
    """Pipeline, gate and advisor tool handlers (IMP-0071)."""

    def _tool_dialectic(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run Tri-Phase Adversarial Loop (Red Team + Transcendence) on a plan text."""
        raw_plan = args.get("plan_text")
        if not isinstance(raw_plan, str) or not raw_plan.strip():
            raise ValueError("dialectic requires a non-empty 'plan_text' string.")
        plan_id = str(args.get("plan_id", "MCP-DIALECTIC")).strip() or "MCP-DIALECTIC"
        risk_level = str(args.get("risk_level", "MEDIUM")).strip().upper() or "MEDIUM"
        force_attack = bool(args.get("force_attack", False))
        execute_chaos = bool(args.get("execute_chaos", False))
        raw_targets = args.get("target_files")
        target_files = (
            [str(item) for item in raw_targets] if isinstance(raw_targets, list) else None
        )

        coordinator = AdversarialLoopCoordinator()
        result = coordinator.run_dialectical_loop(
            plan_id=plan_id,
            plan_text=raw_plan.strip(),
            risk_level=risk_level,
            force_attack=force_attack,
            target_files=target_files,
        )
        payload = result.model_dump()
        if execute_chaos:
            executions = ChaosMatrixExecutor(workspace_root=self.workspace_root).execute_matrix(
                result.verdict.chaos_matrix
            )
            payload["chaos_execution"] = [item.model_dump() for item in executions]
        return payload

    def _tool_staff_brief(self, args: dict[str, Any]) -> dict[str, Any]:
        """Generate adaptive Staff Tech Lead & Mentor brief with strict path confinement."""
        raw_topic = args.get("topic")
        if not isinstance(raw_topic, str) or not raw_topic.strip():
            raise ValueError("staff_brief requires a non-empty 'topic' string.")

        risk_level = str(args.get("risk_level", "MEDIUM")).strip().upper() or "MEDIUM"
        raw_domain = args.get("domain")
        domain = (
            str(raw_domain).strip() if isinstance(raw_domain, str) and raw_domain.strip() else None
        )

        raw_files = args.get("target_files")
        confined_files: list[str] = []
        if raw_files is not None:
            if not isinstance(raw_files, list):
                raise ValueError("'target_files' must be a list of relative file paths.")
            confined_files = [
                self._to_rel_posix(self._resolve_safe_path(str(item))) for item in raw_files
            ]

        engine = StaffMentorEngine(workspace_root=self.workspace_root)
        report = engine.build_brief(
            topic=raw_topic.strip(),
            risk_level=risk_level,
            domain=domain,
            target_files=confined_files,
        )
        quiz_answer = args.get("quiz_answer")
        feedback = None
        if isinstance(quiz_answer, str) and report.quiz_challenge is not None:
            feedback = engine.evaluate_quiz_answer(report.quiz_challenge, quiz_answer)

        return format_report_payload(report, quiz_feedback=feedback)

    def _tool_frontier_advise(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run Frontier Staff Advisor (`o-que-voce-faria`) for Gate 1 or Gate 2 with confinement."""
        raw_topic = args.get("topic")
        if not isinstance(raw_topic, str) or not raw_topic.strip():
            raise ValueError("frontier_advise requires a non-empty 'topic' string.")

        gate_phase = str(args.get("gate_phase", "GATE_1")).strip().upper() or "GATE_1"
        if gate_phase not in ("GATE_1", "GATE_2"):
            raise ValueError("gate_phase must be 'GATE_1' or 'GATE_2'.")

        ticket_id = str(args.get("ticket_id", "MCP-GATE")).strip() or "MCP-GATE"
        risk_level = str(args.get("risk_level", "MEDIUM")).strip().upper() or "MEDIUM"
        audit_passed = bool(args.get("audit_passed", True))

        raw_files = args.get("target_files")
        confined_files: list[str] = []
        if raw_files is not None:
            if not isinstance(raw_files, list):
                raise ValueError("'target_files' must be a list of relative file paths.")
            confined_files = [
                self._to_rel_posix(self._resolve_safe_path(str(item))) for item in raw_files
            ]

        engine = FrontierStaffAdvisorEngine(workspace_root=self.workspace_root)
        if gate_phase == "GATE_2":
            report = engine.advise_gate_2(
                ticket_id=ticket_id,
                topic=raw_topic.strip(),
                audit_passed=audit_passed,
                risk_level=risk_level,
                target_files=confined_files,
            )
        else:
            report = engine.advise_gate_1(
                ticket_id=ticket_id,
                topic=raw_topic.strip(),
                risk_level=risk_level,
                target_files=confined_files,
            )
        return format_advisor_payload(report)

    def _tool_pipeline_checkpoint(self, args: dict[str, Any]) -> dict[str, Any]:
        """Expose the pipeline FSM lifecycle (phases, transitions, Mermaid) read-only."""
        include_mermaid = bool(args.get("include_mermaid", True))
        payload: dict[str, Any] = {
            "phases": list(PIPELINE_PHASES),
            "transitions": [dict(item) for item in PIPELINE_TRANSITIONS],
        }
        if include_mermaid:
            payload["mermaid"] = AutonomousEngineeringGraph.fsm_to_mermaid()
        return payload

    def _tool_swarm_consensus(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run deterministic multi-role review consensus without mutating state."""
        raw_description = args.get("target_description")
        if not isinstance(raw_description, str) or not raw_description.strip():
            raise ValueError("swarm_consensus requires a non-empty 'target_description' string.")
        raw_roles = args.get("reviewer_roles")
        roles: list[str] | None = None
        if isinstance(raw_roles, list) and raw_roles:
            roles = [str(role).strip() for role in raw_roles if str(role).strip()] or None
        try:
            max_workers = int(args.get("max_workers", 3))
        except (TypeError, ValueError):
            max_workers = 3

        coordinator = SwarmCoordinator(workspace_path=self.workspace_root)
        # IMP-0078: explicit use_llm=true forces the LLM executor; absent
        # follows harness auto-detection; false keeps deterministic analyzers.
        use_llm = args.get("use_llm")
        llm_active = False
        llm_model_ref = ""
        if use_llm is not False:
            from corporate_engineer.orchestrator.swarm_llm import (
                build_swarm_llm_executor_for,
                resolve_swarm_llm_settings,
            )

            settings = resolve_swarm_llm_settings()
            if use_llm is True:
                settings = settings.model_copy(update={"enabled": True})
            executor = build_swarm_llm_executor_for(coordinator, settings=settings)
            if executor is not None:
                coordinator.role_executor = executor
                llm_active = True
                llm_model_ref = settings.model_ref
        report = coordinator.run_consensus(
            target_description=raw_description.strip(),
            reviewer_roles=roles,
            max_workers=max(1, min(max_workers, 8)),
        )
        payload = report.model_dump()
        payload["swarm_llm"] = {
            "requested": use_llm,
            "active": llm_active,
            "model_ref": llm_model_ref,
        }
        if not str(payload.get("aggregated_consensus", "")).strip():
            payload["aggregated_consensus"] = " | ".join(
                f"{item['role']}:{item['status']}" for item in payload.get("results", [])
            )
        return payload

    def _tool_sysinit_probe(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run UniversalSysInitEngine strictly in read-only mode (fix=False)."""
        raw_workspace = args.get("workspace_path", ".")
        safe_workspace = self._resolve_safe_path(
            str(raw_workspace) if raw_workspace is not None else ".",
            default_subpath=".",
        )
        use_cache = bool(args.get("use_cache", True))
        skip_mcp_probe = bool(args.get("skip_mcp_probe", False))
        try:
            timeout_seconds = float(args.get("timeout_seconds", 15.0))
        except (TypeError, ValueError):
            timeout_seconds = 15.0

        engine = UniversalSysInitEngine(
            workspace_root=safe_workspace,
            probe_timeout_seconds=timeout_seconds,
        )
        # Least-privilege MCP invariant: always force fix=False regardless of caller payload.
        report = engine.run(
            fix=False,
            use_cache=use_cache,
            skip_mcp_probe=skip_mcp_probe,
        )
        return report.model_dump()


class _RagToolHandlers(_ToolHandlerBase):
    """AST indexing and blast-radius tool handlers (IMP-0071)."""

    def _tool_blast_radius(self, args: dict[str, Any]) -> dict[str, Any]:
        """Execute BlastRadiusAnalyzer for target_file or target_symbol."""
        raw_file = args.get("target_file")
        raw_symbol = args.get("target_symbol")
        max_depth = int(args.get("max_depth", 3))

        rel_file: str | None = None
        if raw_file is not None and str(raw_file).strip():
            rel_file = self._to_rel_posix(self._resolve_safe_path(str(raw_file)))

        symbol = (
            str(raw_symbol).strip() if raw_symbol is not None and str(raw_symbol).strip() else None
        )
        if rel_file is None and symbol is None:
            raise ValueError("blast_radius requires 'target_file' or 'target_symbol'.")

        analyzer = BlastRadiusAnalyzer(workspace_root=self.workspace_root)
        report = analyzer.analyze_impact(
            target_symbol=symbol,
            target_file=rel_file,
            max_depth=max_depth,
        )
        return report.model_dump()

    def _tool_ast_symbols(self, args: dict[str, Any]) -> dict[str, Any]:
        """Extract cached AST symbols for a confined Python file or directory."""
        raw_target = args.get("target_path", ".")
        safe_target = self._resolve_safe_path(str(raw_target), default_subpath=".")
        if not safe_target.exists():
            raise FileNotFoundError(f"Target path does not exist: {raw_target}")

        indexer = CachedASTCodebaseIndexer(root_path=self.workspace_root)
        files_payload = self._collect_ast_files(indexer, safe_target)
        payload: dict[str, Any] = {
            "target_path": self._to_rel_posix(safe_target),
            "total_files": len(files_payload),
            "total_symbols": sum(len(item["symbols"]) for item in files_payload),
            "files": files_payload,
        }
        return payload

    def _collect_ast_files(
        self, indexer: CachedASTCodebaseIndexer, safe_target: Path
    ) -> list[dict[str, Any]]:
        """Collect AST symbols across a single Python file or directory tree."""
        if safe_target.is_file():
            return [
                {
                    "file": self._to_rel_posix(safe_target),
                    "symbols": indexer.get_file_symbols(safe_target),
                }
            ]

        files_payload: list[dict[str, Any]] = []
        for root, dirs, files in os.walk(safe_target):
            dirs[:] = sorted(
                d for d in dirs if not d.startswith(".") and d not in _EXCLUDED_AST_DIRS
            )
            for fname in sorted(files):
                if not fname.endswith(".py"):
                    continue
                py_file = Path(root) / fname
                files_payload.append(
                    {
                        "file": self._to_rel_posix(py_file),
                        "symbols": indexer.get_file_symbols(py_file),
                    }
                )
        return files_payload


class _SystemOneToolHandlers(_ToolHandlerBase):
    """System-One routing and dataset tool handlers (IMP-0071)."""

    def _tool_dataset_extract(self, args: dict[str, Any]) -> dict[str, Any]:
        """Generate the synthetic System-One dataset into the system temp directory."""
        try:
            count = int(args.get("count", 8))
        except (TypeError, ValueError):
            count = 8
        count = max(1, min(count, 64))
        include_wave2 = bool(args.get("include_wave2", True))

        generator = SystemOneDatasetGenerator()
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        output_path = Path(tempfile.gettempdir()) / f"corporate_engineer_dataset_{stamp}.jsonl"
        report = generator.export_dataset(
            output_path=output_path,
            agent_samples=count,
            risk_samples=count,
            commit_samples=count,
            skip_samples=count,
            include_wave2=include_wave2,
        )
        payload = report.model_dump()
        if include_wave2:
            payload["nli_pairs"] = RepoDatasetExtractor.to_nli_pairs(
                generator.generate_failure_triage_samples(max(count, 2))
            )
        return payload

    def _tool_skill_route(self, args: dict[str, Any]) -> dict[str, Any]:
        """Route a prompt to the top-k relevant skills (read-only, hybrid fast-guard)."""
        raw_prompt = args.get("prompt")
        if not isinstance(raw_prompt, str) or not raw_prompt.strip():
            raise ValueError("skill_route requires a non-empty 'prompt' string.")
        try:
            k = int(args.get("k", 3))
        except (TypeError, ValueError):
            k = 3
        k = max(1, min(k, 10))
        include_library = bool(args.get("include_library", True))

        skill_router = SystemOneSkillRouter(workspace_root=self.workspace_root)
        report = skill_router.route_top_k(
            raw_prompt.strip(),
            k=k,
            include_library=include_library,
        )
        return report.model_dump()

    def _tool_active_learning_report(self, args: dict[str, Any]) -> dict[str, Any]:
        """Summarize persisted low-confidence decisions (read-only)."""
        try:
            threshold = float(args.get("threshold", 0.65))
        except (TypeError, ValueError):
            threshold = 0.65
        output_path = self.workspace_root / "data" / "active_learning" / "low_confidence.jsonl"
        report = summarize_active_learning(output_path)
        if threshold != report.threshold:
            report = report.model_copy(update={"threshold": threshold})
        return {
            "report": report.model_dump(),
            "recent": self._read_recent_active_learning_samples(output_path, limit=5),
        }

    @staticmethod
    def _read_recent_active_learning_samples(path: Path, limit: int = 5) -> list[dict[str, Any]]:
        """Read the last N valid JSONL samples (empty list when the file is absent)."""
        if not path.is_file():
            return []
        recent: list[dict[str, Any]] = []
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        for line in reversed(lines):
            if len(recent) >= limit:
                break
            if not line.strip():
                continue
            try:
                recent.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return list(reversed(recent))


class _EvalToolHandlers(_ToolHandlerBase):
    """Evaluation and remediation tool handlers (IMP-0071)."""

    def _tool_eval_scorecard(self, args: dict[str, Any]) -> dict[str, Any]:
        """Execute SemanticCodeEvaluator on a confined file or directory."""
        raw_target = args.get("target_path", ".")
        min_score = float(args.get("min_score", 80.0))
        safe_target = self._resolve_safe_path(str(raw_target), default_subpath=".")
        if not safe_target.exists():
            raise FileNotFoundError(f"Target path does not exist: {raw_target}")

        evaluator = SemanticCodeEvaluator(workspace_root=self.workspace_root)
        if safe_target.is_file():
            content = safe_target.read_text(encoding="utf-8", errors="ignore")
            report = evaluator.evaluate_source(
                content,
                file_path=self._to_rel_posix(safe_target),
                min_passing_score=min_score,
            )
        else:
            report = evaluator.evaluate_directory(safe_target, min_passing_score=min_score)
        return report.model_dump()

    def _tool_fix_auto(self, args: dict[str, Any]) -> dict[str, Any]:
        """Apply conservative AST fixes when allow_mutations=True."""
        raw_target = args.get("target_path", ".")
        dry_run = bool(args.get("dry_run", False))
        safe_target = self._resolve_safe_path(str(raw_target), default_subpath=".")
        if not safe_target.exists():
            raise FileNotFoundError(f"Target path does not exist: {raw_target}")

        fixer = ASTSelfHealingFixer()
        report = (
            fixer.fix_file(safe_target, dry_run=dry_run)
            if safe_target.is_file()
            else fixer.fix_workspace(safe_target, dry_run=dry_run)
        )
        return report.model_dump()

    def _tool_eval_holdout(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run the reproducible holdout evaluation battery (read-only)."""
        from corporate_engineer.eval.holdout import run_default_evaluation

        raw_split = args.get("split", "data/repo_splits/test.jsonl")
        split_path = str(raw_split).strip() or "data/repo_splits/test.jsonl"
        resolved = self._resolve_safe_path(split_path)
        if not resolved.is_file():
            raise FileNotFoundError(f"Split not found inside the workspace: {split_path}")

        report = run_default_evaluation(split_path=resolved, workspace_root=self.workspace_root)
        return report.model_dump()

    def _tool_eval_drift(self, args: dict[str, Any]) -> dict[str, Any]:
        """Compare the latest eval report with the ADR-062 baseline (read-only, IMP-0096)."""
        from corporate_engineer.eval.holdout import check_eval_drift

        raw_adr = args.get("adr", "docs/adr/ADR-062-statistical-rigor-system-one-holdout.md")
        adr_path = self._resolve_safe_path(str(raw_adr))
        reports_dir = self._resolve_safe_path(str(args.get("reports_dir", "data/evals")))
        try:
            tolerance = float(args.get("tolerance", 2.0))
        except (TypeError, ValueError):
            tolerance = 2.0

        drift = check_eval_drift(adr_path, reports_dir=reports_dir, tolerance_pp=tolerance)
        return {"drift": drift, "passed": not drift}

    def _tool_calibration_report(self, args: dict[str, Any]) -> dict[str, Any]:
        """Fit Platt/isotonic calibration over (prob, label) pairs (read-only, IMP-0095)."""
        from corporate_engineer.system_one.calibration import (
            calibration_report,
            load_calibration_pairs,
        )

        raw_pairs = args.get("pairs_path", "data/evals/calibration_pairs.jsonl")
        pairs_path = self._resolve_safe_path(str(raw_pairs))
        if not pairs_path.is_file():
            raise FileNotFoundError(f"Pairs file not found inside the workspace: {raw_pairs}")

        probabilities, labels = load_calibration_pairs(pairs_path)
        return calibration_report(probabilities, labels).model_dump()


class _McpHubToolHandlers(_ToolHandlerBase):
    """MCP hub management tool handlers (IMP-0071)."""

    def _tool_hub_prune_tools(self, args: dict[str, Any]) -> dict[str, Any]:
        """Rank and prune the server's own tool catalog through the enterprise hub."""
        raw_prompt = args.get("prompt")
        if not isinstance(raw_prompt, str) or not raw_prompt.strip():
            raise ValueError("hub_prune_tools requires a non-empty 'prompt' string.")
        try:
            max_tools = int(args.get("max_tools", 5))
        except (TypeError, ValueError):
            max_tools = 5
        max_tools = max(1, min(max_tools, 20))

        hub = MCPEnterpriseHub()
        for spec, _handler in self._tool_catalog.values():
            hub.register_tool(
                MCPNamespacedTool(
                    server_name=self.server_name,
                    tool_name=spec.name,
                    namespaced_name=f"{self.server_name}.{spec.name}",
                    description=spec.description,
                    input_schema=spec.input_schema,
                )
            )
        pruned = hub.prune_tools_for_prompt(
            prompt=raw_prompt.strip(),
            max_tools=max_tools,
            use_semantic_rerank=False,
        )
        return {
            "prompt": raw_prompt.strip(),
            "max_tools": max_tools,
            "total_candidates": len(hub.list_tools()),
            "tools": [tool.tool_name for tool in pruned],
        }


class CorporateToolHandlers(
    _QualityToolHandlers,
    _OrchestratorToolHandlers,
    _RagToolHandlers,
    _SystemOneToolHandlers,
    _EvalToolHandlers,
    _McpHubToolHandlers,
):
    """Registry of domain tool handlers mixed into the MCP server (IMP-0071)."""
