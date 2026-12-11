"""
Native Stdio MCP (Model Context Protocol) Server (IMP-0042 / ADR-036).
Zero-dependency JSON-RPC 2.0 newline-delimited stdio server exposing deterministic
corporate-engineer analysis and audit tools under strict workspace path confinement
and read-only least privilege by default.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TextIO

from corporate_engineer.eval.fixer import ASTSelfHealingFixer
from corporate_engineer.eval.scorecard import SemanticCodeEvaluator
from corporate_engineer.mcp.hub import MCPEnterpriseHub
from corporate_engineer.models import (
    MCPNamespacedTool,
    MCPServerCapabilitiesReport,
    MCPServerToolSpec,
)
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
from corporate_engineer.telemetry.tracer import AgentTracer

MCP_SERVER_NAME = "corporate-engineer-mcp"
MCP_SERVER_VERSION = "0.1.0"
MCP_PROTOCOL_VERSION = "2024-11-05"

# IMP-0067 / ADR-060: curated ECC workflows exposed as MCP prompts.
_CURATED_WORKFLOW_PROMPTS: tuple[str, ...] = (
    "pipeline",
    "plan",
    "review",
    "python-review",
    "test-coverage",
    "feature-dev",
    "sysinit",
    "preflight",
)

# IMP-0052 / ADR-044: tool executions emit traceable spans (RLock-protected tracer).
_SERVER_TRACER = AgentTracer(service_name="corp-pipeline-mcp")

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

_TOOL_SPECS: tuple[MCPServerToolSpec, ...] = (
    MCPServerToolSpec(
        name="blast_radius",
        description=(
            "Compute reverse dependency blast radius and affected tests for a file or symbol."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "target_file": {"type": "string"},
                "target_symbol": {"type": "string"},
                "max_depth": {"type": "integer", "default": 3},
            },
        },
    ),
    MCPServerToolSpec(
        name="eval_scorecard",
        description="Evaluate Python modules against the 5-axis corporate EDD scorecard.",
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "target_path": {"type": "string", "default": "."},
                "min_score": {"type": "number", "default": 80.0},
            },
        },
    ),
    MCPServerToolSpec(
        name="audit_wiring",
        description=(
            "Audit repository auto-wiring across __all__, tests, CLI registration, "
            "and prompt refiner."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {"workspace_path": {"type": "string", "default": "."}},
        },
    ),
    MCPServerToolSpec(
        name="secret_scan",
        description="Scan workspace files for leaked credentials returning masked findings only.",
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {"target_path": {"type": "string", "default": "."}},
        },
    ),
    MCPServerToolSpec(
        name="surgical_tests_plan",
        description=(
            "Plan affected pytest suites from git changes or changed_files without "
            "executing arbitrary commands."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "base_branch": {"type": "string", "default": "main"},
                "max_depth": {"type": "integer", "default": 3},
                "changed_files": {"type": "array", "items": {"type": "string"}},
                "fallback_all": {"type": "boolean", "default": False},
            },
        },
    ),
    MCPServerToolSpec(
        name="ast_symbols",
        description=(
            "Extract cached AST classes, methods, functions, and calls for workspace Python files."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {"target_path": {"type": "string", "default": "."}},
        },
    ),
    MCPServerToolSpec(
        name="dialectic",
        description=(
            "Run Tri-Phase Adversarial Red Team (1.5), Architecture Transcendence (1.6), "
            "and Re-Verification (1.7) returning hardening invariants and Chaos Matrix."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "plan_text": {"type": "string"},
                "plan_id": {"type": "string", "default": "MCP-DIALECTIC"},
                "risk_level": {"type": "string", "default": "MEDIUM"},
                "force_attack": {"type": "boolean", "default": False},
                "execute_chaos": {"type": "boolean", "default": False},
                "target_files": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["plan_text"],
        },
    ),
    MCPServerToolSpec(
        name="staff_brief",
        description=(
            "Synthesize adaptive Senior/Staff Tech Lead & Mentor brief (layman analogy, "
            "production tricks, STAR interview defense + follow-ups, and optional quiz grading)."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "risk_level": {"type": "string", "default": "MEDIUM"},
                "domain": {"type": "string"},
                "target_files": {"type": "array", "items": {"type": "string"}},
                "quiz_answer": {"type": "string"},
            },
            "required": ["topic"],
        },
    ),
    MCPServerToolSpec(
        name="frontier_advise",
        description=(
            "Run the Frontier Staff Advisor (o-que-voce-faria) for Gate 1 or Gate 2 returning "
            "Agency Ladder degree, Pareto trade-offs, falsification triggers, and CONFIRM/DENY/REPROMPT."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "gate_phase": {"type": "string", "default": "GATE_1"},
                "ticket_id": {"type": "string", "default": "MCP-GATE"},
                "risk_level": {"type": "string", "default": "MEDIUM"},
                "audit_passed": {"type": "boolean", "default": True},
                "target_files": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["topic"],
        },
    ),
    MCPServerToolSpec(
        name="env_doctor",
        description=(
            "Run read-only EnvironmentDoctor probe diagnostics across .venv, ONNX runtime/MSVC "
            "DLLs, model artifacts, MCP wrapper, and hooks priority."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "use_cache": {"type": "boolean", "default": True},
            },
        },
    ),
    MCPServerToolSpec(
        name="fix_auto",
        description=(
            "Apply conservative AST self-healing transformations (requires allow_mutations=True)."
        ),
        mutating=True,
        input_schema={
            "type": "object",
            "properties": {
                "target_path": {"type": "string", "default": "."},
                "dry_run": {"type": "boolean", "default": False},
            },
        },
    ),
    MCPServerToolSpec(
        name="pipeline_checkpoint",
        description=(
            "Expose the autonomous pipeline FSM lifecycle (phases, transitions, Mermaid) "
            "read-only without instantiating the graph."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {"include_mermaid": {"type": "boolean", "default": True}},
        },
    ),
    MCPServerToolSpec(
        name="swarm_consensus",
        description=(
            "Run a deterministic multi-role review consensus (read-only analysis, "
            "no workspace mutation)."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "target_description": {"type": "string"},
                "reviewer_roles": {"type": "array", "items": {"type": "string"}},
                "max_workers": {"type": "integer", "default": 3},
            },
            "required": ["target_description"],
        },
    ),
    MCPServerToolSpec(
        name="quality_gate",
        description=(
            "Run the fast quality gate (secret scan + wiring/reachability audit) "
            "read-only on the workspace."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "include_secret_scan": {"type": "boolean", "default": True},
                "include_wiring": {"type": "boolean", "default": True},
            },
        },
    ),
    MCPServerToolSpec(
        name="mutation_plan",
        description=("List AST mutation points for a workspace Python file without modifying it."),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {"target_path": {"type": "string"}},
            "required": ["target_path"],
        },
    ),
    MCPServerToolSpec(
        name="hub_prune_tools",
        description=(
            "Rank and prune the MCP tool catalog for a prompt via the enterprise hub "
            "lexical fast-guard."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "prompt": {"type": "string"},
                "max_tools": {"type": "integer", "default": 5},
            },
            "required": ["prompt"],
        },
    ),
    MCPServerToolSpec(
        name="dataset_extract",
        description=(
            "Generate the synthetic System-One training dataset (Wave 2 optional) into "
            "the system temp directory, never inside the workspace."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "count": {"type": "integer", "default": 8},
                "include_wave2": {"type": "boolean", "default": True},
            },
        },
    ),
    MCPServerToolSpec(
        name="skill_route",
        description=(
            "Route a prompt to the top-k most relevant skills across DAILY and LIBRARY "
            "buckets (lexical fast-guard + selective System-One rerank)."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "prompt": {"type": "string"},
                "k": {"type": "integer", "default": 3},
                "include_library": {"type": "boolean", "default": True},
            },
            "required": ["prompt"],
        },
    ),
    MCPServerToolSpec(
        name="active_learning_report",
        description=(
            "Summarize persisted low-confidence System-One decisions collected for "
            "active learning (read-only)."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "threshold": {"type": "number", "default": 0.65},
            },
        },
    ),
    MCPServerToolSpec(
        name="eval_holdout",
        description=(
            "Run the reproducible holdout evaluation (accuracy, majority baseline, "
            "ECE calibration) over the frozen split (read-only)."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "split": {"type": "string", "default": "data/repo_splits/test.jsonl"},
            },
        },
    ),
    MCPServerToolSpec(
        name="sysinit_probe",
        description=(
            "Run read-only multi-harness /sysinit wake-up probes (Git/state.md drift, "
            "EnvironmentDoctor, ONNX NLI inference, MCP handshake, secret/wiring gate, "
            "and harness adapters) without mutating host or .venv."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "workspace_path": {"type": "string", "default": "."},
                "use_cache": {"type": "boolean", "default": True},
                "skip_mcp_probe": {"type": "boolean", "default": False},
                "timeout_seconds": {"type": "number", "default": 8.0},
            },
        },
    ),
    MCPServerToolSpec(
        name="reality_audit",
        description=(
            "Run the read-only anti-theater reality audit: exercises PreToolUse secret "
            "blocking, the Stop turnover verdict, every harness lifecycle config and the "
            "capability wiring oracle, classifying each capability as REAL_ENFORCED, "
            "DETERMINISTIC_PROXY or COSMETIC_OR_NOOP."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "workspace_path": {"type": "string", "default": "."},
            },
        },
    ),
    MCPServerToolSpec(
        name="phase_contract",
        description=(
            "Audit the executable phase-order contract in read-only mode: Phase 0 "
            "(refiner -> context -> o-que-voce-faria -> mentor) and Gate preconditions "
            "(audit before Gate 2 advisory, advisory before mentor)."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "workspace_path": {"type": "string", "default": "."},
            },
        },
    ),
    MCPServerToolSpec(
        name="contracts_audit",
        description=(
            "Run executable Corp-Pipeline governance contracts in read-only mode: branch "
            "discipline, conventional commits, PR document, state.md sync, ADR integrity, "
            "registry truth and .agents reachability."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "workspace_path": {"type": "string", "default": "."},
                "scope": {
                    "type": "string",
                    "default": "all",
                    "enum": ["all", "commit", "message", "push", "stop", "docs"],
                },
            },
        },
    ),
    MCPServerToolSpec(
        name="structure_audit",
        description=(
            "Run the read-only structural budget audit with ratchet baseline: file LOC "
            "(FAIL > 800, WARN > 400), function LOC (FAIL > 120) and methods per class "
            "(FAIL > 15); a frozen baseline entry that grows is reported as failure."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "workspace_path": {"type": "string", "default": "."},
            },
        },
    ),
)

ToolHandler = Callable[[dict[str, Any]], dict[str, Any]]


def _success_response(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    """Build a JSON-RPC 2.0 success response envelope."""
    payload: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "result": result}
    return payload


def _error_response(req_id: Any, code: int, message: str) -> dict[str, Any]:
    """Build a JSON-RPC 2.0 error response envelope."""
    payload: dict[str, Any] = {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": code, "message": message},
    }
    return payload


def _tool_text_response(req_id: Any, data: dict[str, Any], *, is_error: bool) -> dict[str, Any]:
    """Wrap a tool execution payload inside an MCP tools/call result envelope."""
    result_obj: dict[str, Any] = {
        "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
        "isError": is_error,
    }
    return _success_response(req_id, result_obj)


class CorporateEngineerMCPServer:
    """Zero-dependency JSON-RPC 2.0 stdio MCP server for corporate-engineer tools."""

    def __init__(
        self,
        workspace_root: str | Path = ".",
        allow_mutations: bool = False,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.allow_mutations = bool(allow_mutations)
        self.server_name = MCP_SERVER_NAME
        self.protocol_version = MCP_PROTOCOL_VERSION
        self._tool_catalog = self._build_tool_catalog()

    def _resolve_safe_path(
        self,
        raw_path: str | None,
        default_subpath: str = ".",
    ) -> Path:
        """Resolve a user-supplied path strictly within workspace_root."""
        candidate_str = default_subpath if raw_path is None else str(raw_path).strip()
        if "\x00" in candidate_str:
            raise PermissionError("Path traversal detected: null byte in path.")
        if not candidate_str:
            candidate_str = default_subpath

        candidate = Path(candidate_str)
        resolved = (
            candidate.resolve()
            if candidate.is_absolute()
            else (self.workspace_root / candidate).resolve()
        )
        try:
            resolved.relative_to(self.workspace_root)
        except ValueError as exc:
            raise PermissionError(
                f"Path traversal detected: '{raw_path}' escapes workspace root."
            ) from exc
        return resolved

    def _build_tool_catalog(self) -> dict[str, tuple[MCPServerToolSpec, ToolHandler]]:
        """Bind immutable tool specifications to their handler methods."""
        handlers: dict[str, ToolHandler] = {
            "blast_radius": self._tool_blast_radius,
            "eval_scorecard": self._tool_eval_scorecard,
            "audit_wiring": self._tool_audit_wiring,
            "secret_scan": self._tool_secret_scan,
            "surgical_tests_plan": self._tool_surgical_tests_plan,
            "ast_symbols": self._tool_ast_symbols,
            "dialectic": self._tool_dialectic,
            "staff_brief": self._tool_staff_brief,
            "frontier_advise": self._tool_frontier_advise,
            "env_doctor": self._tool_env_doctor,
            "fix_auto": self._tool_fix_auto,
            "pipeline_checkpoint": self._tool_pipeline_checkpoint,
            "swarm_consensus": self._tool_swarm_consensus,
            "quality_gate": self._tool_quality_gate,
            "mutation_plan": self._tool_mutation_plan,
            "hub_prune_tools": self._tool_hub_prune_tools,
            "dataset_extract": self._tool_dataset_extract,
            "skill_route": self._tool_skill_route,
            "active_learning_report": self._tool_active_learning_report,
            "eval_holdout": self._tool_eval_holdout,
            "sysinit_probe": self._tool_sysinit_probe,
            "reality_audit": self._tool_reality_audit,
            "phase_contract": self._tool_phase_contract,
            "contracts_audit": self._tool_contracts_audit,
            "structure_audit": self._tool_structure_audit,
        }
        return {spec.name: (spec, handlers[spec.name]) for spec in _TOOL_SPECS}

    def _active_specs(self) -> list[MCPServerToolSpec]:
        """Return tool specs visible under current mutation policy."""
        return [
            spec
            for spec, _ in self._tool_catalog.values()
            if self.allow_mutations or not spec.mutating
        ]

    def get_capabilities(self) -> MCPServerCapabilitiesReport:
        """Return structured Pydantic v2 capabilities report for this server instance."""
        return MCPServerCapabilitiesReport(
            server_name=self.server_name,
            protocol_version=self.protocol_version,
            workspace_root=str(self.workspace_root),
            allow_mutations=self.allow_mutations,
            registered_tools=[spec.name for spec in self._active_specs()],
        )

    def list_tools(self) -> list[dict[str, Any]]:
        """Return MCP-formatted tool definitions allowed by the current policy."""
        return [
            {
                "name": spec.name,
                "description": spec.description,
                "inputSchema": spec.input_schema,
            }
            for spec in self._active_specs()
        ]

    def handle_request(self, request: Any) -> dict[str, Any] | None:
        """Process a single JSON-RPC 2.0 message, returning None for notifications."""
        envelope_err, req_id, method = self._validate_envelope(request)
        if envelope_err is not None:
            return envelope_err
        if req_id is None:
            return None

        params_err, params = self._extract_params(request, req_id)
        if params_err is not None:
            return params_err
        return self._dispatch_method(req_id, method, params)

    @staticmethod
    def _validate_envelope(request: Any) -> tuple[dict[str, Any] | None, Any, str]:
        """Validate JSON-RPC 2.0 envelope fields and distinguish notifications."""
        if not isinstance(request, dict):
            return _error_response(None, -32600, "Invalid Request: expected JSON object."), None, ""

        req_id = request.get("id")
        err_id = req_id if "id" in request else None
        if request.get("jsonrpc") != "2.0":
            return (
                _error_response(err_id, -32600, "Invalid Request: jsonrpc must be '2.0'."),
                None,
                "",
            )

        method = request.get("method")
        if not isinstance(method, str) or not method.strip():
            return (
                _error_response(err_id, -32600, "Invalid Request: method must be a string."),
                None,
                "",
            )
        return None, req_id, method

    @staticmethod
    def _extract_params(
        request: dict[str, Any], req_id: Any
    ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        """Validate optional JSON-RPC params object."""
        raw_params = request.get("params")
        if raw_params is None:
            return None, {}
        if isinstance(raw_params, dict):
            return None, raw_params
        return _error_response(req_id, -32602, "Invalid params: expected JSON object."), {}

    def _dispatch_method(self, req_id: Any, method: str, params: dict[str, Any]) -> dict[str, Any]:
        """Dispatch a validated JSON-RPC request to the matching MCP handler."""
        if method == "initialize":
            result_obj: dict[str, Any] = {
                "protocolVersion": self.protocol_version,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "prompts": {"listChanged": False},
                },
                "serverInfo": {"name": self.server_name, "version": MCP_SERVER_VERSION},
            }
            return _success_response(req_id, result_obj)
        if method == "ping":
            ping_obj: dict[str, Any] = {
                "status": "ok",
                "server": self.server_name,
                "workspace_root": str(self.workspace_root),
                "allow_mutations": self.allow_mutations,
            }
            return _success_response(req_id, ping_obj)
        if method == "tools/list":
            list_obj: dict[str, Any] = {"tools": self.list_tools()}
            return _success_response(req_id, list_obj)
        if method == "tools/call":
            return self._handle_tools_call(req_id, params)
        if method == "prompts/list":
            return _success_response(req_id, {"prompts": self.list_prompts()})
        if method == "prompts/get":
            name = str(params.get("name", "")).strip()
            raw_arguments = params.get("arguments")
            arguments = raw_arguments if isinstance(raw_arguments, dict) else {}
            try:
                return _success_response(req_id, self.get_prompt(name, arguments))
            except (ValueError, PermissionError, FileNotFoundError, OSError) as exc:
                return _error_response(req_id, -32602, str(exc))
        return _error_response(req_id, -32601, f"Method not found: {method}")

    def list_prompts(self) -> list[dict[str, Any]]:
        """List curated ECC workflow prompts (IMP-0067 / ADR-060)."""
        return [
            {
                "name": f"corp-{name}",
                "description": f"ECC workflow '{name}' with project context.",
                "arguments": [
                    {
                        "name": "task",
                        "description": "Optional task/context appended to the workflow.",
                        "required": False,
                    }
                ],
            }
            for name in _CURATED_WORKFLOW_PROMPTS
        ]

    def get_prompt(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Resolve one curated workflow prompt with confined file access."""
        clean = name.removeprefix("corp-")
        if clean not in _CURATED_WORKFLOW_PROMPTS:
            raise ValueError(f"Prompt desconhecido: {name}")
        target = self._resolve_safe_path(str(Path(".agents") / "workflows" / f"{clean}.md"))
        if not target.is_file():
            raise FileNotFoundError(f"Workflow não encontrado: {clean}")
        text = target.read_text(encoding="utf-8", errors="ignore")
        task = str((arguments or {}).get("task", "")).strip()
        if task:
            text = f"{text}\n\n## Tarefa\n{task}"
        return {
            "description": f"ECC workflow '{clean}' com contexto do projeto.",
            "messages": [{"role": "user", "content": {"type": "text", "text": text}}],
        }

    def _handle_tools_call(self, req_id: Any, params: dict[str, Any]) -> dict[str, Any]:
        """Validate tool call params and enforce read/mutation policy before execution."""
        parse_err, tool_name, arguments = self._parse_call_params(req_id, params)
        if parse_err is not None:
            return parse_err

        entry = self._tool_catalog.get(tool_name)
        if entry is None:
            return _tool_text_response(
                req_id, {"error": f"Unknown MCP tool: '{tool_name}'."}, is_error=True
            )

        spec, handler = entry
        if spec.mutating and not self.allow_mutations:
            msg = (
                f"Tool '{tool_name}' is disabled: server is in read-only mode "
                "(allow_mutations=False)."
            )
            return _tool_text_response(req_id, {"error": msg}, is_error=True)

        return self._execute_tool_handler(req_id, tool_name, handler, arguments)

    @staticmethod
    def _parse_call_params(
        req_id: Any, params: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str, dict[str, Any]]:
        """Validate tools/call name and arguments fields."""
        tool_name = params.get("name")
        if not isinstance(tool_name, str) or not tool_name.strip():
            return (
                _error_response(req_id, -32602, "Invalid params: 'name' must be a string."),
                "",
                {},
            )

        raw_args = params.get("arguments")
        if raw_args is None:
            return None, tool_name, {}
        if isinstance(raw_args, dict):
            return None, tool_name, raw_args
        return (
            _error_response(req_id, -32602, "Invalid params: 'arguments' must be a JSON object."),
            "",
            {},
        )

    @staticmethod
    def _execute_tool_handler(
        req_id: Any,
        tool_name: str,
        handler: ToolHandler,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute a tool handler with stdout redirected to stderr for stdio frame safety."""
        try:
            with (
                contextlib.redirect_stdout(sys.stderr),
                _SERVER_TRACER.span(f"mcp.tool.{tool_name}"),
            ):
                payload = handler(arguments)
        except (PermissionError, ValueError, FileNotFoundError, OSError) as exc:
            return _tool_text_response(req_id, {"error": str(exc)}, is_error=True)
        except Exception as exc:  # noqa: BLE001
            print(f"[mcp-server] Tool '{tool_name}' error: {exc}", file=sys.stderr)
            return _tool_text_response(
                req_id,
                {"error": f"Tool execution error ({type(exc).__name__}): {exc}"},
                is_error=True,
            )
        return _tool_text_response(req_id, payload, is_error=False)

    def serve(self, stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
        """Run the newline-delimited JSON-RPC 2.0 stdio loop until EOF."""
        in_stream = stdin if stdin is not None else sys.stdin
        out_stream = stdout if stdout is not None else sys.stdout

        try:
            while True:
                raw_line = in_stream.readline()
                if raw_line == "":
                    break
                self._process_raw_line(raw_line, out_stream)
        except BrokenPipeError:
            return 0
        return 0

    def _process_raw_line(self, raw_line: str, out_stream: TextIO) -> None:
        """Parse one stdin line and emit any JSON-RPC response onto stdout."""
        if not raw_line.strip():
            return
        try:
            request_obj = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            self._write_frame(out_stream, _error_response(None, -32700, f"Parse error: {exc}"))
            return

        response = self.handle_request(request_obj)
        if response is not None:
            self._write_frame(out_stream, response)

    @staticmethod
    def _write_frame(out_stream: TextIO, response: dict[str, Any]) -> None:
        """Serialize and flush a single JSON-RPC 2.0 frame onto stdout."""
        out_stream.write(json.dumps(response, ensure_ascii=False) + "\n")
        out_stream.flush()

    def _to_rel_posix(self, path: Path) -> str:
        """Convert an already-confined path to workspace-relative POSIX notation."""
        rel = str(path.relative_to(self.workspace_root)).replace("\\", "/")
        return rel if rel else "."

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

    def _tool_env_doctor(self, args: dict[str, Any]) -> dict[str, Any]:
        """Run read-only EnvironmentDoctor probe diagnostics without mutating host/venv."""
        use_cache = bool(args.get("use_cache", True))
        doctor = EnvironmentDoctor(workspace_root=self.workspace_root)
        report = doctor.run(fix=False, use_cache=use_cache)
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

    # ------------------------------------------------------------------
    # IMP-0052 / ADR-044: runtime activation of shelf-candidate capabilities.
    # All handlers are read-only and deterministic (no LLM, no workspace writes).
    # ------------------------------------------------------------------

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
        report = coordinator.run_consensus(
            target_description=raw_description.strip(),
            reviewer_roles=roles,
            max_workers=max(1, min(max_workers, 8)),
        )
        payload = report.model_dump()
        if not str(payload.get("aggregated_consensus", "")).strip():
            payload["aggregated_consensus"] = " | ".join(
                f"{item['role']}:{item['status']}" for item in payload.get("results", [])
            )
        return payload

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
            timeout_seconds = float(args.get("timeout_seconds", 8.0))
        except (TypeError, ValueError):
            timeout_seconds = 8.0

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
