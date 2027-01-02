"""
Capability Wiring Auditor (IMP-0029 / ADR-028, IMP-0039 / ADR-034).
Enforces continuous auto-wiring and maximum capability power across the entire repository.
Verifies that no orphaned or disconnected modules exist without exports, tests, and integration.
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from corporate_engineer.models import RuntimeReachabilityReport, WiringAuditReport


@dataclass(frozen=True)
class TestASTReferences:
    """AST-extracted imports, identifier references, and test definition flag for a test file."""

    imported_names: frozenset[str]
    referenced_names: frozenset[str]
    has_test_defs: bool


class CapabilityWiringAuditor:
    """Static AST-based auditor verifying end-to-end connectivity of every framework module."""

    def __init__(self, workspace_root: str | Path = ".") -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.src_dir = self.workspace_root / "src" / "corporate_engineer"
        self.tests_dir = self.workspace_root / "tests"

    def _get_top_level_exports(self) -> set[str]:
        """Collect all symbols exported in __all__ across all __init__.py files in src/."""
        exports: set[str] = set()
        if not self.src_dir.exists():
            return exports

        for init_file in self.src_dir.rglob("__init__.py"):
            try:
                tree = ast.parse(init_file.read_text(encoding="utf-8", errors="ignore"))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Assign):
                        for target in node.targets:
                            if (
                                isinstance(target, ast.Name)
                                and target.id == "__all__"
                                and isinstance(node.value, (ast.List, ast.Tuple, ast.Set))
                            ):
                                for elt in node.value.elts:
                                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                        exports.add(elt.value)
            except Exception:  # noqa: BLE001, S112
                continue
        return exports

    @staticmethod
    def _collect_import_aliases(aliases: list[ast.alias], imported_names: set[str]) -> None:
        """Collect imported names, trailing dotted segments, and aliases from AST import nodes."""
        for alias in aliases:
            if alias.name != "*":
                imported_names.add(alias.name)
                imported_names.add(alias.name.split(".")[-1])
            if alias.asname:
                imported_names.add(alias.asname)

    def _extract_test_references(self, file_path: Path) -> TestASTReferences:
        """Parse a test file via AST to extract imports, identifier references, and test defs."""
        imported_names: set[str] = set()
        referenced_names: set[str] = set()
        has_test_defs = False

        try:
            tree = ast.parse(file_path.read_text(encoding="utf-8", errors="ignore"))
        except Exception:  # noqa: BLE001
            return TestASTReferences(
                imported_names=frozenset(),
                referenced_names=frozenset(),
                has_test_defs=False,
            )

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                self._collect_import_aliases(node.names, imported_names)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imported_names.add(node.module)
                    imported_names.add(node.module.split(".")[-1])
                self._collect_import_aliases(node.names, imported_names)
            elif isinstance(node, ast.Name):
                referenced_names.add(node.id)
            elif isinstance(node, ast.Attribute):
                referenced_names.add(node.attr)
            elif (
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name.startswith("test_")
            ) or (isinstance(node, ast.ClassDef) and node.name.startswith("Test")):
                has_test_defs = True

        return TestASTReferences(
            imported_names=frozenset(imported_names),
            referenced_names=frozenset(referenced_names),
            has_test_defs=has_test_defs,
        )

    def _get_test_ast_index(self) -> dict[str, TestASTReferences]:
        """Pre-parse all test_*.py files into an AST reference index."""
        test_index: dict[str, TestASTReferences] = {}
        if not self.tests_dir.exists():
            return test_index

        for t_file in self.tests_dir.glob("test_*.py"):
            test_index[t_file.stem] = self._extract_test_references(t_file)
        return test_index

    @staticmethod
    def _references_module(
        test_refs: TestASTReferences,
        mod_stem: str,
        symbols: list[str],
    ) -> bool:
        """Return True when the parsed test AST imports mod_stem or references a module symbol."""
        if mod_stem in test_refs.imported_names:
            return True
        return any(
            sym in test_refs.imported_names or sym in test_refs.referenced_names for sym in symbols
        )

    def _extract_module_symbols(self, file_path: Path) -> list[str]:
        """Extract public classes and functions defined in a module."""
        symbols: list[str] = []
        try:
            tree = ast.parse(file_path.read_text(encoding="utf-8", errors="ignore"))
            for node in tree.body:
                if isinstance(
                    node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
                ) and not node.name.startswith("_"):
                    symbols.append(node.name)
        except Exception:  # noqa: BLE001, S110
            pass
        return symbols

    @staticmethod
    def _collect_parser_calls(parser_path: Path) -> set[str]:
        """Extract called function names inside cli/parser.py via AST."""
        called: set[str] = set()
        if not parser_path.exists():
            return called
        try:
            tree = ast.parse(parser_path.read_text(encoding="utf-8", errors="ignore"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name):
                        called.add(node.func.id)
                    elif isinstance(node.func, ast.Attribute):
                        called.add(node.func.attr)
        except Exception:  # noqa: BLE001, S110
            pass
        return called

    @staticmethod
    def _collect_main_references(main_path: Path) -> set[str]:
        """Extract referenced handler identifiers inside cli/main.py via AST."""
        referenced: set[str] = set()
        if not main_path.exists():
            return referenced
        try:
            tree = ast.parse(main_path.read_text(encoding="utf-8", errors="ignore"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Name):
                    referenced.add(node.id)
                elif isinstance(node, ast.Attribute):
                    referenced.add(node.attr)
        except Exception:  # noqa: BLE001, S110
            pass
        return referenced

    def _audit_cli_command_wiring(self) -> tuple[set[str], list[str]]:
        """Verify every cli/commands/*.py register_*_parser & handle_* is wired in parser & main."""
        cli_commands_dir = self.src_dir / "cli" / "commands"
        if not cli_commands_dir.exists():
            return set(), []

        parser_path = self.src_dir / "cli" / "parser.py"
        main_path = self.src_dir / "cli" / "main.py"
        called_in_parser = self._collect_parser_calls(parser_path)
        used_in_main = self._collect_main_references(main_path)

        unwired_cli_paths: set[str] = set()
        actions: list[str] = []

        for cmd_file in sorted(cli_commands_dir.glob("*.py")):
            if cmd_file.name == "__init__.py":
                continue
            rel_cmd = str(cmd_file.relative_to(self.workspace_root)).replace("\\", "/")
            try:
                tree = ast.parse(cmd_file.read_text(encoding="utf-8", errors="ignore"))
            except Exception:  # noqa: BLE001
                unwired_cli_paths.add(rel_cmd)
                actions.append(f"Fix syntax errors in CLI command module '{rel_cmd}'.")
                continue

            reg_funcs = [
                n.name
                for n in tree.body
                if isinstance(n, ast.FunctionDef)
                and n.name.startswith("register_")
                and n.name.endswith("_parser")
            ]
            handle_funcs = [
                n.name
                for n in tree.body
                if isinstance(n, ast.FunctionDef) and n.name.startswith("handle_")
            ]

            missing_reg = [fn for fn in reg_funcs if fn not in called_in_parser]
            missing_handle = [fn for fn in handle_funcs if fn not in used_in_main]

            if not parser_path.exists() or not reg_funcs or missing_reg:
                unwired_cli_paths.add(rel_cmd)
                detail = ", ".join(missing_reg) if missing_reg else "register_*_parser"
                actions.append(
                    f"Call {detail} from '{rel_cmd}' inside src/corporate_engineer/cli/parser.py."
                )
            if not main_path.exists() or missing_handle:
                unwired_cli_paths.add(rel_cmd)
                detail = ", ".join(missing_handle) if missing_handle else "handle_*"
                actions.append(
                    f"Dispatch {detail} from '{rel_cmd}' inside src/corporate_engineer/cli/main.py."
                )

        return unwired_cli_paths, actions

    def _audit_refiner_domain_keywords(self) -> tuple[list[str], list[str]]:
        """Verify all module paths declared in ContextAwarePromptRefiner.DOMAIN_KEYWORDS exist."""
        refiner_path = self.src_dir / "prompt" / "refiner.py"
        if not refiner_path.exists():
            return [], []

        broken_paths: list[str] = []
        actions: list[str] = []
        try:
            tree = ast.parse(refiner_path.read_text(encoding="utf-8", errors="ignore"))
        except Exception:  # noqa: BLE001
            return ["src/corporate_engineer/prompt/refiner.py"], [
                "Fix syntax errors in 'src/corporate_engineer/prompt/refiner.py'."
            ]

        domain_keywords_node: ast.expr | None = None
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == "ContextAwarePromptRefiner":
                for item in node.body:
                    if (
                        isinstance(item, ast.AnnAssign)
                        and isinstance(item.target, ast.Name)
                        and item.target.id == "DOMAIN_KEYWORDS"
                    ) or (
                        isinstance(item, ast.Assign)
                        and any(
                            isinstance(t, ast.Name) and t.id == "DOMAIN_KEYWORDS"
                            for t in item.targets
                        )
                    ):
                        domain_keywords_node = item.value

        if domain_keywords_node is None:
            return [], []

        try:
            domain_keywords = ast.literal_eval(domain_keywords_node)
        except Exception:  # noqa: BLE001
            return [], []

        if not isinstance(domain_keywords, dict):
            return [], []

        for domain_name, meta in domain_keywords.items():
            if not isinstance(meta, dict):
                continue
            modules = meta.get("modules", [])
            if not isinstance(modules, list):
                continue
            for mod_rel in modules:
                if not isinstance(mod_rel, str):
                    continue
                candidate = (self.workspace_root / mod_rel).resolve()
                try:
                    candidate.relative_to(self.workspace_root)
                    in_workspace = True
                except ValueError:
                    in_workspace = False
                if not in_workspace or not candidate.exists():
                    if mod_rel not in broken_paths:
                        broken_paths.append(mod_rel)
                    actions.append(
                        f"Fix missing ContextAwarePromptRefiner.DOMAIN_KEYWORDS['{domain_name}'] "
                        f"module path '{mod_rel}' on disk."
                    )

        return broken_paths, actions

    def audit(self) -> WiringAuditReport:
        """Execute full capability wiring audit across src/corporate_engineer/."""
        if not self.src_dir.exists():
            return WiringAuditReport(
                total_modules=0,
                connected_modules=[],
                unwired_modules=[],
                missing_test_modules=[],
                orphan_symbols=[],
                passed=True,
                remediation_actions=["src/corporate_engineer not found in workspace."],
            )

        known_exports = self._get_top_level_exports()
        test_ast_index = self._get_test_ast_index()
        unwired_cli_paths, cli_actions = self._audit_cli_command_wiring()
        broken_refiner_paths, refiner_actions = self._audit_refiner_domain_keywords()

        all_modules: list[Path] = [
            f
            for f in self.src_dir.rglob("*.py")
            if f.name not in ("__init__.py", "__main__.py") and "__pycache__" not in f.parts
        ]

        connected_modules: list[str] = []
        unwired_modules: list[str] = []
        missing_test_modules: list[str] = []
        orphan_symbols: list[str] = []
        remediation_actions: list[str] = [*cli_actions, *refiner_actions]

        for mod_path in all_modules:
            mod_stem = mod_path.stem
            rel_path = str(mod_path.relative_to(self.workspace_root)).replace("\\", "/")
            symbols = self._extract_module_symbols(mod_path)

            # 1. Test coverage check via genuine AST import/reference analysis
            direct_test_name = f"test_{mod_stem}"
            direct_refs = test_ast_index.get(direct_test_name)
            has_direct_test = direct_refs is not None and self._references_module(
                direct_refs, mod_stem, symbols
            )
            has_indirect_test = False

            if not has_direct_test:
                has_indirect_test = any(
                    self._references_module(t_refs, mod_stem, symbols)
                    for t_refs in test_ast_index.values()
                )

            has_test = has_direct_test or has_indirect_test
            if not has_test:
                missing_test_modules.append(rel_path)

            for symbol in symbols:
                if symbol not in known_exports:
                    continue
                referenced = any(
                    symbol in refs.imported_names or symbol in refs.referenced_names
                    for refs in test_ast_index.values()
                )
                if not referenced:
                    orphan_symbols.append(f"{rel_path}:{symbol}")

            # 2. Export & CLI wiring check
            is_cli_cmd = "cli/commands" in rel_path or "cli\\commands" in rel_path
            is_cli_wired = (not is_cli_cmd) or (rel_path not in unwired_cli_paths)
            is_exported = (
                (is_cli_cmd and is_cli_wired)
                or any(s in known_exports for s in symbols)
                or (mod_stem in known_exports)
            )

            # 3. Connection status
            if has_test and is_exported and is_cli_wired:
                connected_modules.append(rel_path)
            else:
                unwired_modules.append(rel_path)
                if not is_exported and not is_cli_cmd:
                    remediation_actions.append(
                        f"Export primary symbols of '{rel_path}' in appropriate __all__ or parent __init__.py."
                    )
                if not has_test:
                    remediation_actions.append(
                        f"Create dedicated test suite tests/test_{mod_stem}.py for '{rel_path}'."
                    )

        for broken_path in broken_refiner_paths:
            if broken_path not in unwired_modules:
                unwired_modules.append(broken_path)

        passed = len(unwired_modules) == 0 and len(missing_test_modules) == 0

        return WiringAuditReport(
            total_modules=len(all_modules),
            connected_modules=connected_modules,
            unwired_modules=unwired_modules,
            missing_test_modules=missing_test_modules,
            orphan_symbols=orphan_symbols,
            passed=passed,
            remediation_actions=remediation_actions,
        )


DEFAULT_OFFLINE_TOOL_ALLOWLIST: tuple[str, ...] = (
    "corporate_engineer.lora.exporter",
    "corporate_engineer.lora.generator",
    "corporate_engineer.lora.validator",
    "corporate_engineer.mcp.circuit_breaker",
    "corporate_engineer.mcp.client",
    # DTO contracts consumed by the offline LoRA tooling (IMP-0072 model package split).
    "corporate_engineer.models.lora",
    "corporate_engineer.quality.storage_cleaner",
    # Read-only spec scaffold report (IMP-0130): reachable via `spec-scaffold` CLI.
    "corporate_engineer.quality.spec_scaffold",
    # Repo bootstrap/init report (IMP-0142): reachable via `init` CLI; no hook/MCP by design.
    "corporate_engineer.quality.init_bootstrap",
    # Deterministic PR/Gate report (IMP-0144): reachable via `pr-report` CLI; renderer only, no hook/MCP.
    "corporate_engineer.quality.pr_report",
    # Reasoning-per-problem template (IMP-0148): reachable via `reasoning-report` CLI; gate check in contracts.
    "corporate_engineer.quality.reasoning_report",
    # Gate unblock explainer (IMP-0150): reachable via `gate-explain` CLI.
    "corporate_engineer.quality.gate_explainer",
    # Traceability matrix (IMP-0152): reachable via `traceability` CLI and
    # `req-traceability` contract; read-only renderer, no hook/MCP surface.
    "corporate_engineer.quality.traceability_matrix",
    # Data classification/redaction + safe-mode (IMP-0145): reachable via `data-governance` CLI
    # and consumed by hooks/telemetry through RedactingLogFilter; no MCP tool by design.
    "corporate_engineer.quality.data_governance",
    # Offline NLI calibration analysis (IMP-0095): reachable via `dataset calibration`.
    "corporate_engineer.system_one.calibration",
    "corporate_engineer.system_one.benchmark",
    "corporate_engineer.system_one.outlines_engine",
    "corporate_engineer.system_one.trainer",
)

# IMP-0123: CLI-only modules are legitimate only when declared here with a
# justification. The allowlist silences the gate but keeps the module visible in the report.
DEFAULT_CLI_ONLY_ALLOWLIST: tuple[str, ...] = (
    # IMP-0136: OpenCode executor is wired through `cli run` (live pipeline path) and graph;
    # not a hook/MCP surface by design.
    "corporate_engineer.orchestrator.code_executor",
    # IMP-0146: 3-layer mentor template is wired through `staff-brief` CLI flags
    # (--brief/--detailed); pure renderer, no hook/MCP surface by design.
    "corporate_engineer.orchestrator.mentor_layers",
    # IMP-0147: deterministic interview/live-coding coach (CLI only).
    "corporate_engineer.orchestrator.interview_coach",
    # IMP-0149: deterministic post-task learning/quiz (CLI only).
    "corporate_engineer.orchestrator.learning_engine",
)


class RuntimeReachabilityAudit:
    """IMP-0052 / ADR-044: prove every domain module is reachable from the live agent loop.

    Reachability is computed over AST import edges of leaf modules only: ``__init__.py``
    re-exports are never treated as a bridge. Roots are the hook scripts actually
    dispatched by ``.agents/hooks.json`` or by the OpenCode harness plugin
    (``.opencode/plugins/corp-pipeline/index.js``), plus the MCP server module.
    """

    MCP_SERVER_MODULE = "corporate_engineer.mcp.server"
    CLI_MAIN_MODULE = "corporate_engineer.cli.main"
    CLI_SURFACE_PREFIX = "corporate_engineer.cli."

    def __init__(
        self,
        workspace_root: str | Path = ".",
        offline_allowlist: Iterable[str] | None = None,
        cli_only_allowlist: Iterable[str] | None = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.src_dir = self.workspace_root / "src" / "corporate_engineer"
        self.hooks_config_path = self.workspace_root / ".agents" / "hooks.json"
        self.hooks_dir = self.workspace_root / ".agents" / "orchestration" / "hooks"
        self.opencode_plugin_path = (
            self.workspace_root / ".opencode" / "plugins" / "corp-pipeline" / "index.js"
        )
        self.offline_allowlist = tuple(
            sorted(
                set(
                    DEFAULT_OFFLINE_TOOL_ALLOWLIST
                    if offline_allowlist is None
                    else offline_allowlist
                )
            )
        )
        self.cli_only_allowlist = tuple(
            sorted(
                set(
                    DEFAULT_CLI_ONLY_ALLOWLIST if cli_only_allowlist is None else cli_only_allowlist
                )
            )
        )

    # ------------------------------------------------------------------ AST layer

    def _module_name(self, path: Path) -> str:
        """Derive the dotted module name for a source file inside src/corporate_engineer."""
        rel = path.relative_to(self.src_dir).with_suffix("")
        return ".".join(["corporate_engineer", *rel.parts])

    def _module_paths(self) -> dict[str, Path]:
        """Collect leaf modules (``__init__``/``__main__`` excluded) mapped by dotted name."""
        if not self.src_dir.exists():
            return {}
        nodes: dict[str, Path] = {}
        for path in sorted(self.src_dir.rglob("*.py")):
            if path.name in ("__init__.py", "__main__.py") or "__pycache__" in path.parts:
                continue
            nodes[self._module_name(path)] = path
        return nodes

    @staticmethod
    def _parse_imports(path: Path, module_name: str) -> set[str]:
        """Extract absolute import targets (module and trailing symbols) from a source file."""
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        except (OSError, SyntaxError):
            return set()

        found: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    parts = module_name.split(".")
                    keep = len(parts) - node.level
                    if keep < 1:
                        continue
                    base = parts[:keep]
                    if node.module:
                        base = [*base, *node.module.split(".")]
                    target = ".".join(base)
                else:
                    target = node.module or ""
                if not target:
                    continue
                found.add(target)
                found.update(f"{target}.{alias.name}" for alias in node.names)
        return found

    @staticmethod
    def _resolve(name: str, known: set[str]) -> set[str]:
        """Resolve an import target to the deepest known module prefix."""
        parts = name.split(".")
        for end in range(len(parts), 0, -1):
            candidate = ".".join(parts[:end])
            if candidate in known:
                return {candidate}
        return set()

    def _build_edges(self, modules: dict[str, Path]) -> dict[str, set[str]]:
        """Build the module import graph without traversing package ``__init__`` files."""
        known = set(modules)
        edges: dict[str, set[str]] = {}
        for module_name, path in modules.items():
            edges[module_name] = set()
            for target in self._parse_imports(path, module_name):
                edges[module_name] |= self._resolve(target, known)
        return edges

    @staticmethod
    def _closure(edges: dict[str, set[str]], roots: Iterable[str]) -> set[str]:
        """Compute the transitive closure of module imports from the given roots."""
        seen: set[str] = set()
        stack = [root for root in roots if root in edges]
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            stack.extend(edges.get(current, set()) - seen)
        return seen

    # ------------------------------------------------------------------ roots

    def _dispatched_hook_names(self) -> list[str]:
        """Read the authoritative hook dispatch names from ``.agents/hooks.json``."""
        if not self.hooks_config_path.is_file():
            return []
        try:
            payload = json.loads(self.hooks_config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []

        names: set[str] = set()
        for entry in payload.values():
            if not isinstance(entry, dict):
                continue
            for event in entry.values():
                if not isinstance(event, list):
                    continue
                for group in event:
                    if not isinstance(group, dict):
                        continue
                    commands: list[str] = []
                    if isinstance(group.get("command"), str):
                        commands.append(group["command"])
                    for hook in group.get("hooks", []):
                        if isinstance(hook, dict) and isinstance(hook.get("command"), str):
                            commands.append(hook["command"])
                    for command in commands:
                        names.update(re.findall(r"run_hook\.py\s+([a-zA-Z0-9_]+)", command))
        return sorted(names)

    def _opencode_plugin_hook_names(self) -> list[str]:
        """IMP-0055: hook names dispatched by the OpenCode harness plugin.

        Treating the harness plugin as a root eliminates the self-reference of
        auditing only ``.agents/hooks.json``: a hook kept alive by the plugin is
        live even if the JSON registry stops dispatching it (and vice versa).
        """
        if not self.opencode_plugin_path.is_file():
            return []
        try:
            source = self.opencode_plugin_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return []
        return sorted(set(re.findall(r"dispatch\(\s*[^,]+,\s*[\"']([a-zA-Z0-9_]+)[\"']", source)))

    def _hook_roots(self, known: set[str]) -> set[str]:
        """Resolve the modules imported by hook scripts actually dispatched at runtime."""
        roots: set[str] = set()
        dispatched = set(self._dispatched_hook_names()) | set(self._opencode_plugin_hook_names())
        for name in sorted(dispatched):
            script = self.hooks_dir / f"{name}.py"
            if not script.is_file():
                continue
            for target in self._parse_imports(script, f"_hook_.{name}"):
                roots |= self._resolve(target, known)
        return roots

    # ------------------------------------------------------------------ audit

    def run(self) -> RuntimeReachabilityReport:
        """Classify every leaf domain module and fail when shelf code is detected."""
        modules = self._module_paths()
        if not modules:
            return RuntimeReachabilityReport(
                total_modules=0,
                passed=True,
                remediation_actions=["src/corporate_engineer not found in workspace."],
            )

        edges = self._build_edges(modules)
        known = set(modules)

        hook_live = self._closure(edges, self._hook_roots(known))
        # A module can be reachable from both surfaces (e.g. the swarm hub is
        # imported by Gate hooks and by MCP tools). Report reachability, not
        # exclusive ownership: subtracting hook_live hid real MCP roots.
        mcp_live = self._closure(edges, {self.MCP_SERVER_MODULE})
        live = hook_live | mcp_live

        allowlisted = set(self.offline_allowlist) & known
        stale_allowlist = sorted(set(self.offline_allowlist) - known)
        cli_allowlisted = set(self.cli_only_allowlist) & known
        stale_cli_allowlist = sorted(set(self.cli_only_allowlist) - known)

        cli_live = self._closure(edges, {self.CLI_MAIN_MODULE})
        domain = {m for m in known if not m.startswith(self.CLI_SURFACE_PREFIX)}

        cli_only = sorted((domain & cli_live) - live - allowlisted)
        cli_only_blocking = [m for m in cli_only if m not in cli_allowlisted]
        orphan = sorted(domain - live - allowlisted - set(cli_only))

        actions: list[str] = []
        for module_name in orphan:
            actions.append(
                f"Wire '{module_name}' into a lifecycle hook or MCP tool handler, "
                "or declare it in DEFAULT_OFFLINE_TOOL_ALLOWLIST with justification."
            )
        for module_name in cli_only_blocking:
            actions.append(
                f"Expose '{module_name}' in the live loop (hook/MCP tool) or allowlist it "
                "as CLI_ONLY with justification."
            )
        for module_name in stale_allowlist:
            actions.append(
                f"Remove stale allowlist entry '{module_name}': module no longer exists."
            )
        for module_name in stale_cli_allowlist:
            actions.append(
                f"Remove stale CLI_ONLY allowlist entry '{module_name}': module no longer exists."
            )

        passed = (
            not orphan and not cli_only_blocking and not stale_allowlist and not stale_cli_allowlist
        )

        return RuntimeReachabilityReport(
            total_modules=len(domain),
            live_hook_modules=sorted(hook_live & domain),
            live_mcp_modules=sorted(mcp_live & domain),
            offline_tool_modules=sorted(allowlisted - live),
            cli_only_modules=cli_only,
            orphan_modules=orphan,
            stale_allowlist_modules=sorted(set(stale_allowlist) | set(stale_cli_allowlist)),
            passed=passed,
            remediation_actions=actions,
        )
