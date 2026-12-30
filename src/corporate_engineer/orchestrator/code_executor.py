"""Code executor contract and OpenCode adapter (IMP-0136 / ADR-071).

The adapter applies changes in the workspace (external command), then the pipeline
collects and validates the resulting diff (workspace-bound, secret-scanned) and
converts it to CodeDiff records. No shell=True; logs are sanitized.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from corporate_engineer.models import CodeDiff, RevisedPromptSpec
from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner


class CodeExecutorError(RuntimeError):
    """Fail-closed executor error with an actionable remediation message."""

    def __init__(self, detail: str, action_required: str) -> None:
        super().__init__(detail)
        self.detail = detail
        self.action_required = action_required


class CodeExecutor(Protocol):
    """Callable contract injected into the graph pipeline."""

    def __call__(self, target: str, spec: RevisedPromptSpec) -> list[CodeDiff] | str: ...


@dataclass(frozen=True)
class OpenCodeExecutorConfig:
    """Configuration for the OpenCode command adapter."""

    command: tuple[str, ...]
    timeout_seconds: float = 300.0
    env_overrides: dict[str, str] | None = None


def _sanitize(text: str, limit: int = 4000) -> str:
    raw = text or ""
    scanner = CanonicalSecretScanner()
    findings = scanner.scan_text(raw, source_identifier="<executor-output>")
    redacted = raw
    for f in findings:
        secret = str(f.get("secret", ""))
        if secret:
            redacted = redacted.replace(secret, "[REDACTED]")
    if len(redacted) > limit:
        return redacted[:limit] + "...<truncated>"
    return redacted


def _is_within_workspace(workspace: Path, candidate: Path) -> bool:
    try:
        resolved = candidate.resolve()
        resolved.relative_to(workspace.resolve())
    except (OSError, ValueError, RuntimeError):
        return False
    # Block symlink escapes by checking each existing parent.
    current = resolved
    while True:
        if current.exists() and current.is_symlink():
            target = current.resolve()
            try:
                target.relative_to(workspace.resolve())
            except (OSError, ValueError, RuntimeError):
                return False
        if current == workspace.resolve() or current.parent == current:
            break
        current = current.parent
    return True


def _collect_changed_files(workspace: Path) -> list[str]:
    proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=str(workspace),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if proc.returncode != 0:
        # Non-git workspace: fall back to empty (caller may use snapshot strategy later).
        return []
    files: list[str] = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1].strip()
        if path:
            files.append(path.replace("\\", "/"))
    return files


def _read_diff_text(workspace: Path) -> str:
    proc = subprocess.run(
        ["git", "diff", "--binary", "HEAD", "--"],
        cwd=str(workspace),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout
    # Include untracked files content as unified-like patch text for scanning.
    names = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard"],
        cwd=str(workspace),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    chunks: list[str] = []
    for rel in names.stdout.splitlines():
        rel = rel.strip()
        if not rel:
            continue
        p = workspace / rel
        if p.is_file():
            try:
                chunks.append(f"+++ {rel}\n{p.read_text(encoding='utf-8', errors='ignore')}")
            except OSError:
                continue
    return "\n".join(chunks)


def collect_codediffs_from_workspace(workspace: Path) -> list[CodeDiff]:
    """Collect changed workspace files as CodeDiff records (fail-closed validation)."""
    workspace = workspace.resolve()
    changed = _collect_changed_files(workspace)
    if not changed:
        # Fallback: best-effort scan of modified tracked files via diff --name-only.
        proc = subprocess.run(
            ["git", "diff", "--name-only", "HEAD", "--"],
            cwd=str(workspace),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        changed = [l.strip().replace("\\", "/") for l in proc.stdout.splitlines() if l.strip()]

    scanner = CanonicalSecretScanner()
    diffs: list[CodeDiff] = []
    for rel in changed:
        candidate = workspace / rel
        if not _is_within_workspace(workspace, candidate):
            raise CodeExecutorError(
                f"Path fora do workspace ou escapando por symlink: {rel}",
                "Restrinja o executor a arquivos dentro do workspace e remova paths absolutos/.. .",
            )
        if not candidate.exists() or not candidate.is_file():
            # Deletions/dirs are ignored for now; executor should produce file edits.
            continue
        content = candidate.read_text(encoding="utf-8", errors="ignore")
        findings = scanner.scan_text(content, source_identifier=rel)
        if findings:
            raise CodeExecutorError(
                f"Segredo detectado no diff/arquivo alterado: {rel}",
                "Remova credenciais/segredos do output gerado antes de prosseguir.",
            )
        diffs.append(
            CodeDiff(
                file_path=rel,
                original_content="",
                new_content=content,
                explanation="Applied by OpenCode executor (workspace diff collected).",
            )
        )

    # Also scan aggregate diff for secrets (covers deleted content/log-like patches).
    aggregate = _read_diff_text(workspace)
    if aggregate:
        findings = scanner.scan_text(aggregate, source_identifier="executor.diff")
        if findings:
            raise CodeExecutorError(
                "Segredo detectado no diff agregado do executor.",
                "Remova credenciais/segredos do output gerado antes de prosseguir.",
            )
    return diffs


class OpenCodeExecutor:
    """OpenCode harness adapter (IMP-0136).

    Default ligado por decisao de Gate 1; fail-closed com acao clara quando indisponivel.
    """

    def __init__(self, config: OpenCodeExecutorConfig, workspace_root: str | Path) -> None:
        self.config = config
        self.workspace_root = Path(workspace_root).resolve()

    @classmethod
    def from_env(cls, workspace_root: str | Path) -> OpenCodeExecutor:
        raw = os.environ.get("CORP_OPENCODE_EXECUTOR_CMD", "").strip()
        command: tuple[str, ...]
        if raw:
            if Path(raw).exists():
                command = (raw,)
            else:
                parsed = tuple(shlex.split(raw, posix=(os.name != "nt")))
                command = (
                    (raw,)
                    if (parsed and not shutil.which(parsed[0]) and Path(raw).exists())
                    else parsed
                )
        else:
            # Default on (Gate 1 decision): try opencode CLI. Configurable via env.
            command = ("opencode", "run")
        timeout = float(os.environ.get("CORP_OPENCODE_EXECUTOR_TIMEOUT", "300") or "300")
        return cls(OpenCodeExecutorConfig(command=command, timeout_seconds=timeout), workspace_root)

    def __call__(self, target: str, spec: RevisedPromptSpec) -> list[CodeDiff] | str:
        workspace = self.workspace_root
        prompt = spec.metaprompt or spec.raw_prompt or target
        prompt_file = workspace / ".opencode" / "imp-0136-prompt.txt"
        prompt_file.parent.mkdir(parents=True, exist_ok=True)
        prompt_file.write_text(prompt, encoding="utf-8")

        cmd = [*self.config.command, "--prompt-file", str(prompt_file)]
        # Fallback: if command is the default "opencode run", also support simple prompt arg form.
        if tuple(self.config.command) == ("opencode", "run"):
            cmd = [*self.config.command, prompt]
        env = os.environ.copy()
        if self.config.env_overrides:
            env.update(self.config.env_overrides)

        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(workspace),
                capture_output=True,
                text=True,
                timeout=self.config.timeout_seconds,
                check=False,
                env=env,
                shell=False,
            )
        except FileNotFoundError as exc:
            raise CodeExecutorError(
                f"Executor OpenCode indisponivel: {exc}",
                "Instale/configure o OpenCode CLI ou defina CORP_OPENCODE_EXECUTOR_CMD; "
                "para simulacao use --dry-run ou desabilite default com CORP_CODE_EXECUTOR=none.",
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise CodeExecutorError(
                f"Executor OpenCode excedeu timeout ({self.config.timeout_seconds}s).",
                "Aumente CORP_OPENCODE_EXECUTOR_TIMEOUT ou reduza o escopo; verifique travamento.",
            ) from exc

        stdout = _sanitize(proc.stdout)
        stderr = _sanitize(proc.stderr)
        if proc.returncode != 0:
            raise CodeExecutorError(
                f"Executor OpenCode falhou (exit={proc.returncode}). stderr={stderr[:500]}",
                "Corrija o comando/configuracao do executor; veja logs sanitizados no details.",
            )

        diffs = collect_codediffs_from_workspace(workspace)
        if not diffs:
            raise CodeExecutorError(
                "Executor OpenCode nao produziu alteracoes no workspace.",
                "Verifique o prompt/escopo; o executor deve aplicar mudancas reais no workspace.",
            )
        # Store minimal evidence in a side-channel file? No: return diffs; graph records details.
        elapsed = round(time.perf_counter() - t0, 3)
        # Attach diagnostic note via explanation (non-sensitive).
        for i, d in enumerate(diffs):
            if i == 0:
                diffs[i] = d.model_copy(
                    update={"explanation": f"{d.explanation} (elapsed={elapsed}s)"}
                )
        _ = stdout  # kept for future details wiring
        return diffs


def resolve_code_executor(
    *,
    workspace_root: str | Path,
    executor_name: str | None,
) -> CodeExecutor | None:
    """Resolve executor by name. Default ligado: 'opencode' when None."""
    name = (executor_name or os.environ.get("CORP_CODE_EXECUTOR", "opencode")).strip().lower()
    if name in {"", "none", "off", "disabled"}:
        return None
    if name == "opencode":
        executor = OpenCodeExecutor.from_env(workspace_root)
        cmd0 = executor.config.command[0] if executor.config.command else ""
        import shutil

        if cmd0 and shutil.which(cmd0) is None and not Path(cmd0).exists():
            raise CodeExecutorError(
                f"Executor OpenCode indisponivel: comando '{cmd0}' nao encontrado no PATH.",
                "Instale/configure o OpenCode CLI, defina CORP_OPENCODE_EXECUTOR_CMD, "
                "ou use --dry-run/--executor none para simulacao.",
            )
        return executor
    raise CodeExecutorError(
        f"Executor desconhecido: {name}",
        "Use --executor opencode ou CORP_CODE_EXECUTOR=opencode/none.",
    )
