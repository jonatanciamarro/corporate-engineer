"""
AST Auto-Refactor & Self-Healing Fixer (IMP-0012).
Applies conservative, deterministic AST transformations using ast.NodeTransformer
to automatically resolve structural violations and type-hinting omissions.

The transformations are applied as surgical text edits over the original source
instead of re-serializing the whole tree, so comments, shebangs, encoding lines
and the formatting of untouched code are preserved.
"""

from __future__ import annotations

import ast
import io
import os
import tokenize
from dataclasses import dataclass
from pathlib import Path

from corporate_engineer.models import FixDetail, FixReport
from corporate_engineer.system_one.router import SystemOneRouter


@dataclass(frozen=True)
class _TextEdit:
    """Replacement of source text between two (1-based line, 0-based char column) positions."""

    start_line: int
    start_col: int
    end_line: int
    end_col: int
    replacement: str


def _char_col(line_text: str, byte_col: int) -> int:
    """Convert an AST UTF-8 byte column offset into a character offset."""
    return len(line_text.encode("utf-8")[:byte_col].decode("utf-8", errors="ignore"))


def _node_span(node: ast.AST, lines: list[str]) -> tuple[int, int, int, int]:
    """Return (start_line, start_col, end_line, end_col) for a located AST node."""
    lineno = getattr(node, "lineno", None)
    col = getattr(node, "col_offset", None)
    if lineno is None or col is None:
        raise ValueError(f"Node {type(node).__name__} has no source position")
    end_lineno = getattr(node, "end_lineno", None) or lineno
    end_col = getattr(node, "end_col_offset", None) or col
    return (
        lineno,
        _char_col(lines[lineno - 1], col),
        end_lineno,
        _char_col(lines[end_lineno - 1], end_col),
    )


def _apply_edits(code: str, edits: list[_TextEdit]) -> str:
    """Apply edits from the end of the file backwards, merging touching spans."""
    lines = code.splitlines(keepends=True)
    line_offsets: list[int] = []
    total = 0
    for line in lines:
        line_offsets.append(total)
        total += len(line)

    def offset(line: int, col: int) -> int:
        return line_offsets[line - 1] + col

    spans = sorted(
        (
            (offset(e.start_line, e.start_col), offset(e.end_line, e.end_col), e.replacement)
            for e in edits
        ),
        key=lambda item: item[0],
    )
    merged: list[list] = []
    for start, end, replacement in spans:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
            merged[-1][2] += replacement
        else:
            merged.append([start, end, replacement])

    patched = code
    for start, end, replacement in sorted(merged, key=lambda item: item[0], reverse=True):
        patched = patched[:start] + replacement + patched[end:]
    return patched


def _signature_colon(source: str, node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[int, int]:
    """Locate the ':' that closes a function signature as (line, char column)."""
    lines = source.splitlines(keepends=True)
    first_body_line = node.body[0].lineno if node.body else node.lineno
    segment = "".join(lines[node.lineno - 1 : first_body_line])
    depth = 0
    for tok in tokenize.generate_tokens(io.StringIO(segment).readline):
        if tok.type != tokenize.OP:
            continue
        if tok.string in "([{":
            depth += 1
        elif tok.string in ")]}":
            depth -= 1
        elif tok.string == ":" and depth == 0:
            return node.lineno + tok.start[0] - 1, tok.start[1]
    raise ValueError(f"Could not locate the signature colon of {node.name}()")


class InitReturnAnnotationFixer(ast.NodeTransformer):
    """Adds '-> None' return annotation to __init__ methods lacking explicit return types."""

    def __init__(self, file_path: str = "", source: str = "") -> None:
        super().__init__()
        self.file_path = file_path
        self.source = source
        self.fixes: list[FixDetail] = []
        self.edits: list[_TextEdit] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        self.generic_visit(node)
        if node.name == "__init__" and node.returns is None and self.source:
            try:
                line, col = _signature_colon(self.source, node)
            except ValueError:
                return node
            self.edits.append(_TextEdit(line, col, line, col, " -> None"))
            self.fixes.append(
                FixDetail(
                    file_path=self.file_path,
                    rule_name="init_return_none",
                    line_number=node.lineno,
                    description="Adicionada anotação de retorno '-> None' ao método __init__",
                    original_snippet="def __init__(...):",
                    fixed_snippet="def __init__(...) -> None:",
                )
            )
        return node


class MutableDefaultArgumentFixer(ast.NodeTransformer):
    """Replaces mutable default arguments ([], {}) with None and injects body preambles."""

    def __init__(self, file_path: str = "", source: str = "") -> None:
        super().__init__()
        self.file_path = file_path
        self.source = source
        self.fixes: list[FixDetail] = []
        self.edits: list[_TextEdit] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        self.generic_visit(node)
        self._transform_function_args(node)
        return node

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AsyncFunctionDef:
        self.generic_visit(node)
        self._transform_function_args(node)
        return node

    def _transform_function_args(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        defaults = node.args.defaults
        if not defaults or not self.source:
            return

        lines = self.source.splitlines(keepends=True)
        preamble = self._collect_mutable_defaults(node, lines)
        if not preamble:
            return

        # Insert the defensive preamble on its own line right after the docstring
        # (or after the signature line when there is no docstring).
        is_docstring = (
            bool(node.body)
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)
        )
        if is_docstring:
            insert_after = node.body[0].end_lineno or node.body[0].lineno
        else:
            try:
                insert_after = _signature_colon(self.source, node)[0]
            except ValueError:
                return
        if insert_after >= len(lines):
            return

        indent = " " * (node.col_offset + 4)
        block = "".join(
            f"{indent}if {name} is None:\n{indent}    {name} = {ast.unparse(default)}\n"
            for name, default in preamble
        )
        self.edits.append(_TextEdit(insert_after + 1, 0, insert_after + 1, 0, block))
        self._mirror_preamble_into_tree(node, preamble, is_docstring)

    def _collect_mutable_defaults(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef, lines: list[str]
    ) -> list[tuple[str, ast.expr]]:
        """Replace mutable defaults with None and return the (arg name, default) pairs."""
        args = node.args.args
        defaults = node.args.defaults
        # Align defaults with corresponding positional arguments
        offset = len(args) - len(defaults)
        preamble: list[tuple[str, ast.expr]] = []
        for i, default in enumerate(defaults):
            arg = args[offset + i]
            if not isinstance(default, (ast.List, ast.Dict, ast.Set)):
                continue
            try:
                start_line, start_col, end_line, end_col = _node_span(default, lines)
            except ValueError:
                continue
            self.edits.append(_TextEdit(start_line, start_col, end_line, end_col, "None"))
            preamble.append((arg.arg, default))
            self.fixes.append(
                FixDetail(
                    file_path=self.file_path,
                    rule_name="mutable_default_argument",
                    line_number=node.lineno,
                    description=(
                        f"Substituído argumento padrão mutável '{arg.arg}' por None "
                        "com inicialização defensiva no corpo"
                    ),
                    original_snippet=f"{arg.arg}={ast.unparse(default)}",
                    fixed_snippet=f"{arg.arg}=None",
                )
            )
        return preamble

    @staticmethod
    def _mirror_preamble_into_tree(
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        preamble: list[tuple[str, ast.expr]],
        is_docstring: bool,
    ) -> None:
        """Mirror the preamble into the tree so later transformers evaluate the healed body."""
        preamble_stmts: list[ast.stmt] = []
        for name, default in preamble:
            test = ast.Compare(
                left=ast.Name(id=name, ctx=ast.Load()),
                ops=[ast.Is()],
                comparators=[ast.Constant(value=None)],
            )
            assign = ast.Assign(
                targets=[ast.Name(id=name, ctx=ast.Store())],
                value=default,
            )
            preamble_stmts.append(ast.If(test=test, body=[assign], orelse=[]))
        insert_idx = 1 if is_docstring else 0
        for stmt in reversed(preamble_stmts):
            node.body.insert(insert_idx, stmt)


class RedundantPassCleaner(ast.NodeTransformer):
    """Removes redundant 'pass' statements when docstrings or other statements are present."""

    def __init__(self, file_path: str = "", source: str = "") -> None:
        super().__init__()
        self.file_path = file_path
        self.source = source
        self.fixes: list[FixDetail] = []
        self.edits: list[_TextEdit] = []

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.ClassDef:
        self.generic_visit(node)
        self._clean_body(node)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        self.generic_visit(node)
        self._clean_body(node)
        return node

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AsyncFunctionDef:
        self.generic_visit(node)
        self._clean_body(node)
        return node

    def _clean_body(
        self, node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef | ast.Module
    ) -> None:
        if len(node.body) <= 1:
            return
        lines = self.source.splitlines(keepends=True) if self.source else []
        new_body: list[ast.stmt] = []
        for stmt in node.body:
            if not isinstance(stmt, ast.Pass) or not lines:
                new_body.append(stmt)
                continue
            line_text = lines[stmt.lineno - 1].strip()
            if line_text != "pass" and not line_text.startswith(("pass ", "pass#")):
                # 'pass' shares its line with other code: leave it untouched.
                new_body.append(stmt)
                continue
            end_line = stmt.end_lineno or stmt.lineno
            if end_line < len(lines):
                self.edits.append(_TextEdit(stmt.lineno, 0, end_line + 1, 0, ""))
            else:
                self.edits.append(
                    _TextEdit(
                        stmt.lineno,
                        0,
                        end_line,
                        len(lines[end_line - 1].rstrip("\n")),
                        "",
                    )
                )
            self.fixes.append(
                FixDetail(
                    file_path=self.file_path,
                    rule_name="redundant_pass",
                    line_number=stmt.lineno,
                    description="Removida instrução 'pass' redundante",
                    original_snippet="pass",
                    fixed_snippet="",
                )
            )
        node.body = new_body


class ASTSelfHealingFixer:
    """Enterprise self-healing AST auto-refactoring engine with System-One risk guardrails."""

    def __init__(self, router: SystemOneRouter | None = None) -> None:
        self.router = router if router is not None else SystemOneRouter()

    def fix_code(self, code: str, file_path: str = "snippet.py") -> tuple[str, list[FixDetail]]:
        """Parses, applies transformations and returns refactored code and fix details."""
        tree = ast.parse(code)
        all_fixes: list[FixDetail] = []
        all_edits: list[_TextEdit] = []

        # 1. __init__ return annotation
        init_fixer = InitReturnAnnotationFixer(file_path=file_path, source=code)
        tree = init_fixer.visit(tree)
        all_fixes.extend(init_fixer.fixes)
        all_edits.extend(init_fixer.edits)

        # 2. Mutable default arguments
        mutable_fixer = MutableDefaultArgumentFixer(file_path=file_path, source=code)
        tree = mutable_fixer.visit(tree)
        all_fixes.extend(mutable_fixer.fixes)
        all_edits.extend(mutable_fixer.edits)

        # 3. Redundant pass cleaner
        pass_cleaner = RedundantPassCleaner(file_path=file_path, source=code)
        tree = pass_cleaner.visit(tree)
        all_fixes.extend(pass_cleaner.fixes)
        all_edits.extend(pass_cleaner.edits)

        if not all_fixes:
            return code, []

        fixed_code = _apply_edits(code, all_edits)

        # Syntactic safety check: ensure result parses cleanly
        ast.parse(fixed_code)

        return fixed_code, all_fixes

    def fix_file(self, file_path: str | Path, dry_run: bool = False) -> FixReport:
        """Applies auto-refactoring to an individual python file."""
        path = Path(file_path).resolve()
        if not path.exists():
            raise FileNotFoundError(f"Arquivo não encontrado: {path}")

        original_code = path.read_text(encoding="utf-8")
        fixed_code, details = self.fix_code(original_code, file_path=str(path))

        is_modified = len(details) > 0 and fixed_code.strip() != original_code.strip()

        # System-One Risk Guardrail
        risk_level = "LOW"
        if details:
            diff_summary = f"Auto-refactor on {path.name}: {len(details)} AST fixes applied."
            risk_decision = self.router.assess_risk(diff_summary)
            risk_level = "HIGH" if risk_decision.decision else "LOW"

        if is_modified and not dry_run:
            path.write_text(fixed_code, encoding="utf-8")

        return FixReport(
            total_files_analyzed=1,
            files_modified=1 if is_modified else 0,
            fixes_applied=details,
            dry_run=dry_run,
            system_one_risk=risk_level,
            success=True,
        )

    def fix_workspace(self, path: str | Path = ".", dry_run: bool = False) -> FixReport:
        """Scans a directory tree, fixing structural violations across python files."""
        root = Path(path).resolve()
        ignored_dirs = {
            ".git",
            ".venv",
            "venv",
            "__pycache__",
            "build",
            "dist",
            ".pytest_cache",
            ".mypy_cache",
            ".ruff_cache",
        }

        files_to_scan: list[Path] = []
        if root.is_file():
            files_to_scan.append(root)
        else:
            for walk_root, dirs, files in os.walk(root):
                dirs[:] = sorted(d for d in dirs if d not in ignored_dirs and not d.startswith("."))
                for fname in sorted(files):
                    if fname.endswith(".py"):
                        files_to_scan.append(Path(walk_root) / fname)

        all_details: list[FixDetail] = []
        files_modified = 0

        for f in files_to_scan:
            rep = self.fix_file(f, dry_run=dry_run)
            if rep.files_modified > 0:
                files_modified += 1
                all_details.extend(rep.fixes_applied)

        # Global risk
        global_risk = "LOW"
        if all_details:
            risk_decision = self.router.assess_risk(
                f"Workspace auto-refactor: {len(all_details)} fixes across {files_modified} files."
            )
            global_risk = "HIGH" if risk_decision.decision else "LOW"

        return FixReport(
            total_files_analyzed=len(files_to_scan),
            files_modified=files_modified,
            fixes_applied=all_details,
            dry_run=dry_run,
            system_one_risk=global_risk,
            success=True,
        )
