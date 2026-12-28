"""Executable Corp-Pipeline governance contracts (IMP-0065 / ADR-058).

Turns prose mandates into deterministic checks consumed by git hooks,
``audit --contracts`` and the Stop hook.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import threading
import time
from pathlib import Path

from corporate_engineer.models import (
    ContractAuditReport,
    ContractSeverity,
    ContractViolation,
)

_BRANCH_RE = re.compile(r"^(feat|fix|docs|perf|refactor|test|chore)/[A-Za-z0-9._-]+$")
_COMMIT_RE = re.compile(r"^(feat|fix|refactor|perf|test|docs|chore)(\([^)]+\))?: .+")
_MERGE_COMMIT_RE = re.compile(r"^(Merge|Revert) ")
_STATE_BRANCH_RE = re.compile(r"\*\*Branch Ativa\*\*\s*\|\s*`([^`]+)`")
_ADR_FILE_RE = re.compile(r"^ADR-(\d+)-")
_REGISTRY_ROW_RE = re.compile(r"\|\s*[^|]+\|\s*`([A-Za-z_]\w*)`\s*\(`([^`]+)`\)")
_TICKET_RE = re.compile(r"(IMP-\d{4})")
_REQ_ID_RE = re.compile(r"REQ-IMP-\d{4}-\d{2}")
_THR_ID_RE = re.compile(r"THR-IMP-\d{4}-\d{2}")
_ABS_PATH_RE = re.compile(r"(?:[A-Za-z]:\\[^\s`\"']+|/(?:Users|home)/[^\s`\"']+)")
_SPEC_SECRET_RES: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA|OPENSSH|EC|DSA|PGP) PRIVATE KEY-----"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
)

# IMP-0114: state.md e lido em toda sessao -- o historico vive no arquivo de
# docs/history/ e este teto e um ratchet (so desce, nunca sobe).
STATE_SIZE_CEILING_BYTES = 45_000

_SCOPES: dict[str, tuple[str, ...]] = {
    "commit": ("branch-discipline",),
    "message": ("conventional-commit",),
    "push": ("branch-discipline", "pr-document"),
    "stop": ("state-sync",),
    "docs": (
        "adr-integrity",
        "registry-truth",
        "agents-reachability",
        "spec-traceability",
        "threat-traceability",
    ),
    "all": (
        "branch-discipline",
        "conventional-commit",
        "pr-document",
        "state-sync",
        "adr-integrity",
        "registry-truth",
        "agents-reachability",
        "spec-traceability",
        "threat-traceability",
    ),
}

_REFERENCE_GLOBS: tuple[str, ...] = (
    ".agents/workflows/*.md",
    ".agents/orchestration/*.md",
    ".agents/agents/*.md",
    ".opencode/commands/*.md",
    ".claude/commands/*.md",
)
_REFERENCE_FILES: tuple[str, ...] = (
    ".agents/hooks.json",
    "opencode.json",
    ".mcp.json",
    ".claude/settings.json",
    ".codex/hooks.json",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
)

_BACKLOG_SECTION_RE = re.compile(r"^###[^\n]*?(IMP-\d{4})", re.MULTILINE)
_BACKLOG_STATUS_RE = re.compile(r"^- \*\*Status\*\*: `([A-Z_]+)`([^\n]*)", re.MULTILINE)
_BACKLOG_BRANCH_RE = re.compile(r"branch `([^`]+)`")


def _backlog_implemented_entries(text: str) -> list[tuple[str, str]]:
    """Return (IMP id, branch) for backlog entries marked IMPLEMENTED with a branch (IMP-0088)."""
    entries: list[tuple[str, str]] = []
    current = ""
    for line in text.splitlines():
        section = _BACKLOG_SECTION_RE.match(line)
        if section:
            current = section.group(1)
            continue
        status = _BACKLOG_STATUS_RE.match(line)
        if status and current and status.group(1) == "IMPLEMENTED":
            branch = _BACKLOG_BRANCH_RE.search(status.group(2))
            if branch:
                entries.append((current, branch.group(1)))
    return entries


def _branch_merged_into_head(workspace_root: Path, branch: str) -> bool:
    """Best-effort: True when ``branch`` is already an ancestor of HEAD (IMP-0088)."""
    try:
        completed = subprocess.run(
            ["git", "merge-base", "--is-ancestor", branch, "HEAD"],
            cwd=str(workspace_root),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return completed.returncode == 0


def _iter_spec_files(specs_root: Path) -> list[Path]:
    if not specs_root.is_dir():
        return []
    return sorted(p for p in specs_root.rglob("*.md") if p.is_file())


def _scan_spec_safety(
    spec_file: Path, text: str, *, contract_id: str = "spec-traceability"
) -> list[ContractViolation]:
    violations: list[ContractViolation] = []
    rel = spec_file.as_posix()
    for pattern in _SPEC_SECRET_RES:
        if pattern.search(text):
            violations.append(
                ContractViolation(
                    contract_id=contract_id,
                    severity=ContractSeverity.BLOCK,
                    detail=f"Segredo detectado na spec: {rel}.",
                    remediation="Remova credenciais/segredos da spec versionada.",
                )
            )
            break
    abs_match = _ABS_PATH_RE.search(text)
    if abs_match:
        violations.append(
            ContractViolation(
                contract_id=contract_id,
                severity=ContractSeverity.BLOCK,
                detail=f"Caminho absoluto local na spec {rel}: {abs_match.group(0)}.",
                remediation="Use caminhos relativos ao workspace na spec (calibrado IMP-0127).",
            )
        )
    return violations


class ContractEnforcer:
    """Audit Corp-Pipeline governance contracts deterministically and offline."""

    def __init__(
        self,
        workspace_root: str | Path = ".",
        base_branch: str = "main",
        allowlist_path: str | Path | None = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.base_branch = base_branch
        self.allowlist_path = (
            Path(allowlist_path)
            if allowlist_path is not None
            else self.workspace_root / ".agents" / "orchestration" / "reachability-allowlist.json"
        )
        self._lock = threading.RLock()
        self._local = threading.local()

    # -- public API -------------------------------------------------------
    def audit(self, scope: str = "all", commit_message: str | None = None) -> ContractAuditReport:
        """Run the requested contract scope and return an immutable report."""
        started = time.perf_counter()
        requested = _SCOPES.get(scope, _SCOPES["all"])
        with self._lock:
            violations: list[ContractViolation] = []
            checked: list[str] = []
            for contract_id in requested:
                checked.append(contract_id)
                handler = getattr(self, f"_check_{contract_id.replace('-', '_')}", None)
                if handler is None:
                    violations.append(
                        ContractViolation(
                            contract_id=contract_id,
                            severity=ContractSeverity.BLOCK,
                            detail=f"Contrato desconhecido: {contract_id}",
                        )
                    )
                    continue
                violations.extend(handler(commit_message))

            unique: dict[tuple[str, str, str], ContractViolation] = {}
            for violation in violations:
                key = (violation.contract_id, violation.severity.value, violation.detail)
                unique[key] = violation
            final = list(unique.values())
            passed = not any(v.severity == ContractSeverity.BLOCK for v in final)

        return ContractAuditReport(
            workspace_root=str(self.workspace_root),
            passed=passed,
            violations=final,
            checked_contracts=checked,
            duration_ms=round((time.perf_counter() - started) * 1000.0, 3),
        )

    # -- infrastructure ---------------------------------------------------
    def _is_git_repo(self) -> bool:
        return (self.workspace_root / ".git").exists()

    def _git(self, *args: str) -> str | None:
        """Run a bounded read-only git command; None means unavailable (fail closed)."""
        try:
            completed = subprocess.run(
                ["git", *args],
                cwd=str(self.workspace_root),
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        except subprocess.TimeoutExpired:
            self._local.git_failure = "timeout de 15s"
            return None
        except (OSError, subprocess.SubprocessError) as exc:
            self._local.git_failure = f"{type(exc).__name__}: {exc}"
            return None
        if completed.returncode != 0:
            self._local.git_failure = completed.stderr.strip() or f"exit {completed.returncode}"
            return None
        self._local.git_failure = ""
        return completed.stdout.strip()

    def _git_unavailable(self) -> ContractViolation:
        reason = getattr(self._local, "git_failure", "") or "motivo desconhecido"
        return ContractViolation(
            contract_id="git-availability",
            severity=ContractSeverity.BLOCK,
            detail=f"Git indisponível para o contrato: {reason}",
            remediation="Verifique o repositório e o PATH antes de prosseguir.",
        )

    # -- 1. branch discipline ---------------------------------------------
    def _check_branch_discipline(
        self, commit_message: str | None = None
    ) -> list[ContractViolation]:
        if not self._is_git_repo():
            return []
        branch = self._git("rev-parse", "--abbrev-ref", "HEAD")
        if branch is None:
            return [self._git_unavailable()]
        if branch in {"main", "master"}:
            return [
                ContractViolation(
                    contract_id="branch-discipline",
                    severity=ContractSeverity.BLOCK,
                    detail=f"Commit direto na branch base '{branch}' é proibido.",
                    remediation="Crie uma branch feat/fix/docs/... antes de commitar.",
                )
            ]
        if not _BRANCH_RE.match(branch):
            return [
                ContractViolation(
                    contract_id="branch-discipline",
                    severity=ContractSeverity.BLOCK,
                    detail=f"Nome de branch fora do padrão: '{branch}'.",
                    remediation="Use <tipo>/<slug>, ex.: feat/IMP-0065-auto-pipeline.",
                )
            ]
        return []

    # -- 2. conventional commit -------------------------------------------
    def _check_conventional_commit(
        self, commit_message: str | None = None
    ) -> list[ContractViolation]:
        message = (commit_message or "").strip()
        if not message and self._is_git_repo():
            message = (self._git("log", "-1", "--format=%s") or "").strip()
        if not message or _MERGE_COMMIT_RE.match(message):
            return []
        if _COMMIT_RE.match(message):
            return []
        return [
            ContractViolation(
                contract_id="conventional-commit",
                severity=ContractSeverity.BLOCK,
                detail=f"Assunto fora do padrão Conventional Commits: {message[:120]!r}.",
                remediation="Use feat|fix|refactor|perf|test|docs|chore(escopo): descrição.",
            )
        ]

    # -- 3. PR document ---------------------------------------------------
    def _check_pr_document(self, commit_message: str | None = None) -> list[ContractViolation]:
        if not self._is_git_repo():
            return []
        branch = self._git("rev-parse", "--abbrev-ref", "HEAD")
        if branch is None:
            return [self._git_unavailable()]
        if branch in {"main", "master"}:
            return []
        merge_base = self._git("merge-base", "HEAD", f"origin/{self.base_branch}")
        if merge_base is None:
            merge_base = self._git("merge-base", "HEAD", self.base_branch)
        if merge_base is None:
            return []
        changed = self._git("diff", "--name-only", f"{merge_base}..HEAD")
        if changed is None:
            return [self._git_unavailable()]
        if not changed:
            return []
        if any(line.startswith("docs/pull_requests/") for line in changed.splitlines()):
            return []
        return [
            ContractViolation(
                contract_id="pr-document",
                severity=ContractSeverity.BLOCK,
                detail="Branch à frente da base sem alteração em docs/pull_requests/PR-CORP-*.md.",
                remediation="Crie/atualize o documento do PR antes do push.",
            )
        ]

    # -- 4. state.md sync -------------------------------------------------
    def _check_state_sync(self, commit_message: str | None = None) -> list[ContractViolation]:
        state_path = self.workspace_root / "state.md"
        if not state_path.is_file():
            return []
        violations: list[ContractViolation] = []
        text = state_path.read_text(encoding="utf-8", errors="ignore")
        match = _STATE_BRANCH_RE.search(text)
        recorded = match.group(1).strip() if match else ""
        branch = self._git("rev-parse", "--abbrev-ref", "HEAD") if self._is_git_repo() else None
        if self._is_git_repo() and branch is None:
            violations.append(self._git_unavailable())
        elif (
            branch
            and recorded
            and recorded != branch
            and not (
                # Post-merge drift is expected: state.md may name a branch just
                # merged into HEAD. Unmerged (or unknown) divergence still blocks.
                self._is_git_repo()
                and self._git("merge-base", "--is-ancestor", recorded, "HEAD") is not None
            )
        ):
            violations.append(
                ContractViolation(
                    contract_id="state-branch",
                    severity=ContractSeverity.BLOCK,
                    detail=f"state.md registra '{recorded}' mas HEAD está em '{branch}'.",
                    remediation="Atualize 'Branch Ativa' no state.md.",
                )
            )

        try:
            state_size = state_path.stat().st_size
        except OSError:
            state_size = 0
        if state_size > STATE_SIZE_CEILING_BYTES:
            violations.append(
                ContractViolation(
                    contract_id="state-size",
                    severity=ContractSeverity.BLOCK,
                    detail=(f"state.md tem {state_size} bytes (teto {STATE_SIZE_CEILING_BYTES})."),
                    remediation=(
                        "Arquive ondas e changelog antigos em docs/history/state_archive_v2.md."
                    ),
                )
            )

        if self._is_git_repo():
            last_commit = self._git("log", "-1", "--format=%ct")
            if last_commit:
                try:
                    if state_path.stat().st_mtime < int(last_commit):
                        violations.append(
                            ContractViolation(
                                contract_id="state-stale",
                                severity=ContractSeverity.WARN,
                                detail="state.md é mais antigo que o último commit.",
                                remediation="Faça o turnover do state.md antes de concluir.",
                            )
                        )
                except (ValueError, OSError):
                    pass
            dirty = self._git("status", "--porcelain")
            if dirty:
                violations.append(
                    ContractViolation(
                        contract_id="state-dirty",
                        severity=ContractSeverity.WARN,
                        detail=f"{len(dirty.splitlines())} arquivo(s) não commitado(s) no working tree.",
                        remediation="Commite ou descarte antes do turnover.",
                    )
                )
        return violations

    # -- 5. ADR integrity --------------------------------------------------
    def _check_adr_integrity(self, commit_message: str | None = None) -> list[ContractViolation]:
        adr_dir = self.workspace_root / "docs" / "adr"
        if not adr_dir.is_dir():
            return []
        violations: list[ContractViolation] = []
        by_number: dict[str, list[Path]] = {}
        for path in sorted(adr_dir.glob("ADR-*.md")):
            match = _ADR_FILE_RE.match(path.name)
            if match:
                by_number.setdefault(match.group(1), []).append(path)
        for number, paths in sorted(by_number.items()):
            if len(paths) > 1:
                violations.append(
                    ContractViolation(
                        contract_id="adr-duplicate",
                        severity=ContractSeverity.BLOCK,
                        detail=f"ADR-{number} duplicado: {', '.join(p.name for p in paths)}.",
                        remediation="Renumere um dos ADRs para o próximo número livre.",
                    )
                )

        backlog = self.workspace_root / ".agents" / "orchestration" / "improvement-backlog.md"
        backlog_text = (
            backlog.read_text(encoding="utf-8", errors="ignore") if backlog.is_file() else ""
        )
        for path in sorted(adr_dir.glob("ADR-*.md")):
            text = path.read_text(encoding="utf-8", errors="ignore")
            missing = []
            if not re.search(r"^# ADR-\d+", text, re.MULTILINE):
                missing.append("título")
            if not re.search(r"status", text, re.IGNORECASE):
                missing.append("status")
            if not re.search(r"decis|decision", text, re.IGNORECASE):
                missing.append("decisão")
            if not re.search(r"consequ|consequence", text, re.IGNORECASE):
                missing.append("consequências")
            if missing:
                violations.append(
                    ContractViolation(
                        contract_id="adr-sections",
                        severity=ContractSeverity.WARN,
                        detail=f"{path.name}: seções ausentes: {', '.join(missing)}.",
                        remediation="Complete o ADR com título, status, decisão e consequências.",
                    )
                )
            if re.search(r"\*\*Status\*\*:\s*Proposto", text):
                ticket_match = _TICKET_RE.search(path.name) or _TICKET_RE.search(text)
                if ticket_match and backlog_text:
                    ticket = ticket_match.group(1)
                    block = re.search(
                        rf"###[^\n]*{re.escape(ticket)}[^\n]*\n(?:[^\n]*\n)*?"
                        r"- \*\*Status\*\*: `([^`]+)`",
                        backlog_text,
                    )
                    if block and block.group(1) in {"IMPLEMENTED", "VERIFIED"}:
                        violations.append(
                            ContractViolation(
                                contract_id="adr-status",
                                severity=ContractSeverity.BLOCK,
                                detail=(
                                    f"{path.name} segue 'Proposto' mas {ticket} está "
                                    f"{block.group(1)} no backlog."
                                ),
                                remediation="Atualize o status do ADR após o Gate.",
                            )
                        )
        return violations

    # -- 6. registry truth -------------------------------------------------
    def _resolve_registered_path(self, raw_path: str) -> Path | None:
        candidates = [
            self.workspace_root / raw_path,
            self.workspace_root / "src" / "corporate_engineer" / raw_path,
        ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        return None

    @staticmethod
    def _defines_symbol(path: Path, symbol: str) -> bool:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        except (OSError, SyntaxError):
            return False
        for node in ast.walk(tree):
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name == symbol:
                    return True
            elif isinstance(node, ast.alias):
                if (node.asname or node.name.rsplit(".", 1)[-1]) == symbol:
                    return True
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == symbol:
                        return True
        return False

    def _check_registry_truth(self, commit_message: str | None = None) -> list[ContractViolation]:
        registry = self.workspace_root / ".agents" / "orchestration" / "integration-registry.md"
        violations: list[ContractViolation] = []
        if registry.is_file():
            for line in registry.read_text(encoding="utf-8", errors="ignore").splitlines():
                for symbol, raw_path in _REGISTRY_ROW_RE.findall(line):
                    target = self._resolve_registered_path(raw_path)
                    if target is None:
                        violations.append(
                            ContractViolation(
                                contract_id="registry-truth",
                                severity=ContractSeverity.BLOCK,
                                detail=f"{symbol}: arquivo '{raw_path}' não encontrado.",
                                remediation="Corrija o caminho no integration-registry.md.",
                            )
                        )
                        continue
                    if not self._defines_symbol(target, symbol):
                        violations.append(
                            ContractViolation(
                                contract_id="registry-truth",
                                severity=ContractSeverity.BLOCK,
                                detail=f"{symbol} não está definido em {raw_path} (drift de registro).",
                                remediation="Implemente o símbolo ou corrija/remova a linha do registro.",
                            )
                        )

        # IMP-0088: an IMPLEMENTED entry whose branch is already merged is registry
        # drift -- warn so the turnover promotes it to VERIFIED (never block).
        backlog = self.workspace_root / ".agents" / "orchestration" / "improvement-backlog.md"
        if backlog.is_file() and self._is_git_repo():
            backlog_text = backlog.read_text(encoding="utf-8", errors="ignore")
            for imp_id, branch in _backlog_implemented_entries(backlog_text):
                if _branch_merged_into_head(self.workspace_root, branch):
                    violations.append(
                        ContractViolation(
                            contract_id="backlog-drift",
                            severity=ContractSeverity.WARN,
                            detail=(
                                f"{imp_id} está IMPLEMENTED mas a branch '{branch}' "
                                "já foi mergeada no HEAD."
                            ),
                            remediation="Promova o item para VERIFIED no turnover do backlog.",
                        )
                    )
        return violations

    # -- 7. .agents reachability ------------------------------------------
    def _agents_items(self) -> list[tuple[str, Path]]:
        items: list[tuple[str, Path]] = []
        for skill in sorted((self.workspace_root / ".agents" / "skills").glob("*/SKILL.md")):
            items.append((f"skill:{skill.parent.name}", skill))
        for agent in sorted((self.workspace_root / ".agents" / "agents").glob("*.md")):
            items.append((f"agent:{agent.stem}", agent))
        for command in sorted((self.workspace_root / ".opencode" / "commands").glob("*.md")):
            items.append((f"command:{command.stem}", command))
        for command in sorted((self.workspace_root / ".claude" / "commands").glob("*.md")):
            items.append((f"command:{command.stem}", command))
        return items

    def _reference_haystack(self, exclude: Path) -> str:
        chunks: list[str] = []
        for pattern in _REFERENCE_GLOBS:
            for path in self.workspace_root.glob(pattern):
                if path.is_file() and path.resolve() != exclude.resolve():
                    chunks.append(path.read_text(encoding="utf-8", errors="ignore"))
        for relative in _REFERENCE_FILES:
            path = self.workspace_root / relative
            if path.is_file():
                chunks.append(path.read_text(encoding="utf-8", errors="ignore"))
        return "\n".join(chunks).lower()

    def _load_allowlist(self) -> tuple[dict[str, str], list[ContractViolation]]:
        if not self.allowlist_path.is_file():
            return {}, []
        try:
            data = json.loads(self.allowlist_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return {}, [
                ContractViolation(
                    contract_id="agents-reachability-allowlist",
                    severity=ContractSeverity.WARN,
                    detail=f"Allowlist ilegível: {exc}.",
                    remediation="Corrija o JSON da allowlist.",
                )
            ]
        entries = data.get("entries", []) if isinstance(data, dict) else []
        allowlist: dict[str, str] = {}
        problems: list[ContractViolation] = []
        for entry in entries:
            if not isinstance(entry, dict):
                problems.append(
                    ContractViolation(
                        contract_id="agents-reachability-allowlist",
                        severity=ContractSeverity.WARN,
                        detail=f"Entrada inválida na allowlist: {entry!r}.",
                    )
                )
                continue
            ident = str(entry.get("id", "")).strip()
            reason = str(entry.get("reason", "")).strip()
            if not ident or not reason:
                problems.append(
                    ContractViolation(
                        contract_id="agents-reachability-allowlist",
                        severity=ContractSeverity.WARN,
                        detail=f"Entrada sem id/reason: {entry!r}.",
                        remediation="Toda exceção exige justificativa versionada.",
                    )
                )
                continue
            allowlist[ident] = reason
        return allowlist, problems

    def _check_spec_traceability(
        self, commit_message: str | None = None
    ) -> list[ContractViolation]:
        """Cross-check REQ IDs in docs/specs against test citations (IMP-0125/ADR-069, calibrado BLOCK em IMP-0127)."""
        specs_root = self.workspace_root / "docs" / "specs"
        spec_files = _iter_spec_files(specs_root)
        if not spec_files:
            return []

        violations: list[ContractViolation] = []
        defined: dict[str, str] = {}
        for spec_file in spec_files:
            text = spec_file.read_text(encoding="utf-8", errors="ignore")
            violations.extend(_scan_spec_safety(spec_file, text))
            if spec_file.name != "requirements.md":
                continue
            seen_in_file: set[str] = set()
            for req_id in _REQ_ID_RE.findall(text):
                rel = spec_file.relative_to(self.workspace_root).as_posix()
                if req_id in seen_in_file:
                    violations.append(
                        ContractViolation(
                            contract_id="spec-traceability",
                            severity=ContractSeverity.BLOCK,
                            detail=f"ID de requisito duplicado {req_id} em {rel}.",
                            remediation="Mantenha IDs REQ-IMP-XXXX-NN ?nicos por spec (calibrado IMP-0127).",
                        )
                    )
                else:
                    seen_in_file.add(req_id)
                    defined.setdefault(req_id, rel)

        tests_root = self.workspace_root / "tests"
        cited: set[str] = set()
        if tests_root.is_dir():
            for test_file in sorted(tests_root.rglob("*.py")):
                if not test_file.is_file():
                    continue
                try:
                    text = test_file.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                cited.update(_REQ_ID_RE.findall(text))

        for req_id, rel in sorted(defined.items()):
            if req_id not in cited:
                violations.append(
                    ContractViolation(
                        contract_id="spec-traceability",
                        severity=ContractSeverity.BLOCK,
                        detail=f"Requisito sem teste citado: {req_id} ({rel}).",
                        remediation="Cite o ID REQ no nome/docstring de um teste ou remova o requisito (calibrado IMP-0127).",
                    )
                )
        for req_id in sorted(cited - set(defined)):
            violations.append(
                ContractViolation(
                    contract_id="spec-traceability",
                    severity=ContractSeverity.BLOCK,
                    detail=f"Teste cita requisito inexistente na spec: {req_id}.",
                    remediation="Defina o ID em docs/specs/IMP-XXXX/requirements.md ou remova a cita??o (calibrado IMP-0127).",
                )
            )
        return violations

    def _check_threat_traceability(
        self, commit_message: str | None = None
    ) -> list[ContractViolation]:
        """Cross-check THR IDs in docs/specs/*/threats.md against test citations (IMP-0128).

        WARN on orphan/citation-without-definition (pilot, calibratable); BLOCK on secrets.
        No threats.md => no-op.
        """
        specs_root = self.workspace_root / "docs" / "specs"
        if not specs_root.is_dir():
            return []
        threat_files = sorted(p for p in specs_root.glob("*/threats.md") if p.is_file())
        if not threat_files:
            return []

        violations: list[ContractViolation] = []
        defined: dict[str, str] = {}
        for threat_file in threat_files:
            text = threat_file.read_text(encoding="utf-8", errors="ignore")
            violations.extend(
                _scan_spec_safety(threat_file, text, contract_id="threat-traceability")
            )
            seen_in_file: set[str] = set()
            for thr_id in _THR_ID_RE.findall(text):
                rel = threat_file.relative_to(self.workspace_root).as_posix()
                if thr_id in seen_in_file:
                    violations.append(
                        ContractViolation(
                            contract_id="threat-traceability",
                            severity=ContractSeverity.WARN,
                            detail=f"ID de amea?a duplicado {thr_id} em {rel}.",
                            remediation="Mantenha IDs THR-IMP-XXXX-NN ?nicos por spec.",
                        )
                    )
                else:
                    seen_in_file.add(thr_id)
                    defined.setdefault(thr_id, rel)

        tests_root = self.workspace_root / "tests"
        cited: set[str] = set()
        if tests_root.is_dir():
            for test_file in sorted(tests_root.rglob("*.py")):
                if not test_file.is_file():
                    continue
                try:
                    text = test_file.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                cited.update(_THR_ID_RE.findall(text))

        for thr_id, rel in sorted(defined.items()):
            if thr_id not in cited:
                violations.append(
                    ContractViolation(
                        contract_id="threat-traceability",
                        severity=ContractSeverity.WARN,
                        detail=f"Amea?a STRIDE sem teste de abuso citado: {thr_id} ({rel}).",
                        remediation="Cite o ID THR em um teste de abuso/seguran?a ou remova a amea?a.",
                    )
                )
        for thr_id in sorted(cited - set(defined)):
            violations.append(
                ContractViolation(
                    contract_id="threat-traceability",
                    severity=ContractSeverity.WARN,
                    detail=f"Teste cita amea?a inexistente na spec: {thr_id}.",
                    remediation="Defina o ID em docs/specs/IMP-XXXX/threats.md ou remova a cita??o.",
                )
            )
        return violations

    def _check_agents_reachability(
        self, commit_message: str | None = None
    ) -> list[ContractViolation]:
        items = self._agents_items()
        if not items:
            return []
        allowlist, violations = self._load_allowlist()
        orphans: list[str] = []
        for ident, path in items:
            name = ident.split(":", 1)[1]
            if name.lower() in self._reference_haystack(path):
                continue
            if ident in allowlist:
                continue
            orphans.append(ident)
        if orphans:
            violations.append(
                ContractViolation(
                    contract_id="agents-reachability",
                    severity=ContractSeverity.BLOCK,
                    detail=(
                        f"{len(orphans)} item(ns) de .agents sem referência: "
                        f"{', '.join(orphans[:15])}."
                    ),
                    remediation="Conecte a workflow/hook/CLI ou registre na allowlist com justificativa.",
                )
            )
        stale = sorted(set(allowlist) - set(orphans))
        if stale:
            violations.append(
                ContractViolation(
                    contract_id="agents-reachability-allowlist",
                    severity=ContractSeverity.WARN,
                    detail=f"{len(stale)} entrada(s) podre(s) na allowlist: {', '.join(stale[:10])}.",
                    remediation="Remova entradas que já foram conectadas ou não existem mais.",
                )
            )
        return violations
