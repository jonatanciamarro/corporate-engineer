"""
Native Stdio MCP (Model Context Protocol) Server (IMP-0042 / ADR-036).
Zero-dependency JSON-RPC 2.0 newline-delimited stdio server exposing deterministic
corporate-engineer analysis and audit tools under strict workspace path confinement
and read-only least privilege by default.
"""

from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path
from typing import Any, TextIO

from corporate_engineer.mcp.tool_handlers import CorporateToolHandlers
from corporate_engineer.mcp.tool_specs import TOOL_SPECS, ToolHandler
from corporate_engineer.models.mcp import (
    MCPServerCapabilitiesReport,
    MCPServerToolSpec,
)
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


class CorporateEngineerMCPServer(CorporateToolHandlers):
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
            "hook_quality_gate": self._tool_hook_quality_gate,
            "mutation_plan": self._tool_mutation_plan,
            "hub_prune_tools": self._tool_hub_prune_tools,
            "dataset_extract": self._tool_dataset_extract,
            "skill_route": self._tool_skill_route,
            "active_learning_report": self._tool_active_learning_report,
            "eval_holdout": self._tool_eval_holdout,
            "eval_drift": self._tool_eval_drift,
            "calibration_report": self._tool_calibration_report,
            "sysinit_probe": self._tool_sysinit_probe,
            "reality_audit": self._tool_reality_audit,
            "phase_contract": self._tool_phase_contract,
            "contracts_audit": self._tool_contracts_audit,
            "structure_audit": self._tool_structure_audit,
        }
        return {spec.name: (spec, handlers[spec.name]) for spec in TOOL_SPECS}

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
