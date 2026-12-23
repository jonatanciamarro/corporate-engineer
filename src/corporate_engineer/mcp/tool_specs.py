"""MCP tool specifications catalog (IMP-0071 / ADR-061).

The immutable ``MCPServerToolSpec`` definitions live here so the protocol core in
``mcp/server.py`` stays within its structural budget.
"""

from __future__ import annotations

from typing import Any, Protocol

from corporate_engineer.models import MCPServerToolSpec


class ToolHandler(Protocol):
    """Callable executing one MCP tool handler with its JSON arguments."""

    def __call__(self, args: dict[str, Any]) -> dict[str, Any]: ...


TOOL_SPECS: tuple[MCPServerToolSpec, ...] = (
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
            "Run a multi-role review consensus (read-only analysis, no workspace "
            "mutation). LLM-backed when use_llm=true or enabled inside the "
            "harness; deterministic fallback is labelled STATIC_PROXY."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "target_description": {"type": "string"},
                "reviewer_roles": {"type": "array", "items": {"type": "string"}},
                "max_workers": {"type": "integer", "default": 3},
                "use_llm": {
                    "type": "boolean",
                    "description": (
                        "Force the LLM swarm executor (default: auto-detect the "
                        "harness session; false = deterministic only)"
                    ),
                },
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
        name="hook_quality_gate",
        description=(
            "Run the fast quality gate and return Claude Code hook JSON for an "
            "mcp_tool handler: {} when it passes, {'decision': 'block', 'reason': ...} "
            "when it fails (keeps the agent working at Stop). Read-only."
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
        name="eval_drift",
        description=(
            "Compare the latest persisted eval report with the ADR-062 §8 baseline and "
            "list accuracy drift beyond the tolerance (read-only, IMP-0096)."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "adr": {
                    "type": "string",
                    "default": "docs/adr/ADR-062-statistical-rigor-system-one-holdout.md",
                },
                "reports_dir": {"type": "string", "default": "data/evals"},
                "tolerance": {"type": "number", "default": 2.0},
            },
        },
    ),
    MCPServerToolSpec(
        name="calibration_report",
        description=(
            "Fit Platt/isotonic calibration over (prob, label) pairs and report ECE/Brier "
            "before and after (read-only, IMP-0095)."
        ),
        mutating=False,
        input_schema={
            "type": "object",
            "properties": {
                "pairs_path": {
                    "type": "string",
                    "default": "data/evals/calibration_pairs.jsonl",
                },
            },
            "required": ["pairs_path"],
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
                "timeout_seconds": {"type": "number", "default": 15.0},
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
