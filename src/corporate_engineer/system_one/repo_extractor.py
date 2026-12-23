"""
Real Repository Dataset Extractor & Anti-Leakage Splitter for System-One (IMP-0049 / ADR-042).
Harvests commits, ADRs, and backlog items with CanonicalSecretScanner sanitization,
SHA-256 deduplication, grouped train/val/test splits, and NLI pair synthesis.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from corporate_engineer.git_utils import _is_dubious_ownership_error, _summarize_git_stderr
from corporate_engineer.models import (
    RepoDatasetSourceStats,
    RepoExtractionReport,
    TrainingSample,
)

if TYPE_CHECKING:
    from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner

_CONVENTIONAL_COMMIT_RE = re.compile(
    r"^(feat|fix|refactor|test|docs|chore|perf|ci)(?:\([^)]+\))?!?:\s*(.+)$",
    re.IGNORECASE,
)
_IMP_HEADER_RE = re.compile(r"^###\s+(?:🔹\s+)?(IMP-\d+):\s*(.+)$")
_HIGH_RISK_PATH_MARKERS: tuple[str, ...] = (
    "mcp/",
    "security",
    "secret",
    "auth",
    "token",
    "models.py",
    "pyproject.toml",
    "doctor.py",
    "hooks_runner.py",
)
_LOW_RISK_PATH_MARKERS: tuple[str, ...] = ("docs/", "readme", ".md", "tests/", ".gitignore")

_AGENT_LABELS: tuple[str, ...] = (
    "architect",
    "tdd-guide",
    "code-reviewer",
    "python-reviewer",
    "security-reviewer",
    "rag-pipeline-reviewer",
    "build-error-resolver",
    "refactor-cleaner",
)
_COMMIT_LABELS: tuple[str, ...] = ("feat", "fix", "refactor", "test", "docs", "chore")


class RepoDatasetExtractor:
    """Extrator determinístico de datasets reais do repositório para o Sistema 1."""

    def __init__(
        self,
        workspace_root: str | Path = ".",
        git_runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
        secret_scanner: CanonicalSecretScanner | None = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self._git_runner = git_runner
        if secret_scanner is not None:
            self._scanner = secret_scanner
        else:
            from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner

            self._scanner = CanonicalSecretScanner()

    def _confine_path(self, target: str | Path) -> Path:
        raw = str(target)
        if "\x00" in raw:
            raise ValueError("Invalid null byte in output path.")
        candidate = Path(raw)
        resolved = (
            candidate.resolve()
            if candidate.is_absolute()
            else (self.workspace_root / candidate).resolve()
        )
        try:
            resolved.relative_to(self.workspace_root)
        except ValueError as exc:
            raise ValueError(
                f"Output path '{resolved}' must reside inside workspace '{self.workspace_root}'."
            ) from exc
        return resolved

    def _run_git_log(
        self,
        max_commits: int,
        timeout: float,
        *,
        since: str | None = None,
        skip_merges: bool = False,
    ) -> tuple[str, list[str]]:
        cmd = [
            "git",
            "-c",
            f"safe.directory={self.workspace_root.as_posix()}",
            "log",
            f"-n{max(1, max_commits)}",
            "--numstat",
            "--format=@@@COMMIT@@@%H|%s",
        ]
        if since:
            cmd.append(f"--since={since}")
        if skip_merges:
            cmd.append("--no-merges")
        runner = self._git_runner or subprocess.run
        try:
            proc = runner(
                cmd,
                check=False,
                capture_output=True,
                text=True,
                cwd=str(self.workspace_root),
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return "", [f"Git log timeout after {timeout:.1f}s; skipped commit history."]
        except (subprocess.SubprocessError, OSError) as exc:
            return "", [f"Git log subprocess error: {exc}"]

        if proc.returncode == 0:
            return proc.stdout, []

        if _is_dubious_ownership_error(proc.returncode, proc.stderr):
            return "", [f"Git dubious ownership warning: {_summarize_git_stderr(proc.stderr)}"]
        return "", [
            f"Git log returned code {proc.returncode}: {_summarize_git_stderr(proc.stderr)}"
        ]

    @staticmethod
    def _infer_commit_risk(files: list[str], subject: str) -> str:
        lowered_subject = subject.lower()
        lowered_files = [f.lower() for f in files]
        if any(
            marker in fpath or marker in lowered_subject
            for marker in _HIGH_RISK_PATH_MARKERS
            for fpath in (lowered_files or [lowered_subject])
        ):
            return "True"
        if lowered_files and all(
            any(m in fpath for m in _LOW_RISK_PATH_MARKERS) for fpath in lowered_files
        ):
            return "False"
        return "False"

    def extract_from_git_history(
        self,
        max_commits: int = 200,
        timeout: float = 15.0,
        *,
        since: str | None = None,
        skip_merges: bool = False,
    ) -> tuple[list[tuple[TrainingSample, str]], int, list[str]]:
        """Extract commit classification and risk samples from real git history.

        ``since`` bounds the window (e.g. after an evaluation seal) and
        ``skip_merges`` drops merge commits -- both keep a holdout extractable
        from commits that could not have informed model selection.
        """
        stdout, warnings = self._run_git_log(
            max_commits=max_commits, timeout=timeout, since=since, skip_merges=skip_merges
        )
        if not stdout.strip():
            return [], 0, warnings

        blocks = [b for b in stdout.split("@@@COMMIT@@@") if b.strip()]
        collected: list[tuple[TrainingSample, str]] = []
        commits_scanned = 0

        for block in blocks:
            lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
            if not lines or "|" not in lines[0]:
                continue
            commit_hash, subject = lines[0].split("|", 1)
            commits_scanned += 1
            source_group = f"commit:{commit_hash[:12]}"
            changed_files: list[str] = []
            for stat_line in lines[1:]:
                parts = stat_line.split("\t")
                if len(parts) == 3:
                    changed_files.append(parts[2].strip())

            files_summary = ", ".join(changed_files[:6]) if changed_files else "workspace"
            match = _CONVENTIONAL_COMMIT_RE.match(subject.strip())
            if match:
                raw_type = match.group(1).lower()
                commit_type = "chore" if raw_type in ("perf", "ci") else raw_type
                collected.append(
                    (
                        TrainingSample(
                            instruction=(
                                "Classifique o tipo de commit convencional adequado para a mudança "
                                "(feat, fix, refactor, test, docs, chore)."
                            ),
                            input=f"{subject.strip()}\nArquivos: {files_summary}",
                            output=commit_type,
                            task_type="classification",
                            metadata={
                                "target": "commit_classification",
                                "source": "git_log",
                                "source_group": source_group,
                            },
                        ),
                        source_group,
                    )
                )

            risk_label = self._infer_commit_risk(changed_files, subject)
            collected.append(
                (
                    TrainingSample(
                        instruction=(
                            "Avalie se a alteração de código ou diff introduz alto risco "
                            "estrutural ou de segurança."
                        ),
                        input=f"Commit: {subject.strip()}\nArquivos: {files_summary}",
                        output=risk_label,
                        task_type="noul",
                        metadata={
                            "target": "risk_assessment",
                            "source": "git_log",
                            "source_group": source_group,
                        },
                    ),
                    source_group,
                )
            )

        return collected, commits_scanned, warnings

    @staticmethod
    def _infer_agent_from_text(text: str) -> str:
        lowered = text.lower()
        if any(k in lowered for k in ("secret", "security", "owasp", "token", "auth", "bearer")):
            return "security-reviewer"
        if any(k in lowered for k in ("pytest", "tdd", "mutation", "cobertura", "test_")):
            return "tdd-guide"
        if any(k in lowered for k in ("ast", "call graph", "rag", "blast radius", "index")):
            return "rag-pipeline-reviewer"
        if any(k in lowered for k in ("refator", "refactor", "clean", "duplic")):
            return "refactor-cleaner"
        if any(k in lowered for k in ("mypy", "typing", "pep 8", "ruff", "python")):
            return "python-reviewer"
        if any(k in lowered for k in ("build", "import", "erro", "fallback", "doctor")):
            return "build-error-resolver"
        return "architect"

    def extract_from_adrs(self) -> tuple[list[tuple[TrainingSample, str]], int]:
        """Extract architectural routing and risk samples from docs/adr/ADR-*.md."""
        adr_dir = self.workspace_root / "docs" / "adr"
        if not adr_dir.exists():
            return [], 0

        collected: list[tuple[TrainingSample, str]] = []
        adrs_scanned = 0
        for adr_file in sorted(adr_dir.glob("ADR-*.md")):
            text = adr_file.read_text(encoding="utf-8", errors="ignore")
            if not text.strip():
                continue
            adrs_scanned += 1
            source_group = f"adr:{adr_file.stem}"
            first_line = next(
                (ln.lstrip("# ").strip() for ln in text.splitlines() if ln.strip()), adr_file.stem
            )
            snippet = " ".join(text.splitlines()[:18])[:500]
            agent = self._infer_agent_from_text(f"{first_line} {snippet}")

            collected.append(
                (
                    TrainingSample(
                        instruction=(
                            "Selecione o subagente especialista mais indicado para atender a "
                            "esta solicitação."
                        ),
                        input=f"{first_line}\n{snippet}",
                        output=agent,
                        task_type="classification",
                        metadata={
                            "target": "agent_routing",
                            "source": "adr",
                            "source_group": source_group,
                        },
                    ),
                    source_group,
                )
            )
            collected.append(
                (
                    TrainingSample(
                        instruction=(
                            "Avalie se a alteração de código ou diff introduz alto risco "
                            "estrutural ou de segurança."
                        ),
                        input=f"{first_line}\n{snippet}",
                        output="True",
                        task_type="noul",
                        metadata={
                            "target": "risk_assessment",
                            "source": "adr",
                            "source_group": source_group,
                        },
                    ),
                    source_group,
                )
            )

        return collected, adrs_scanned

    def extract_from_backlog(self) -> tuple[list[tuple[TrainingSample, str]], int]:
        """Extract agent routing samples from .agents/orchestration/improvement-backlog.md."""
        backlog_path = self.workspace_root / ".agents" / "orchestration" / "improvement-backlog.md"
        if not backlog_path.exists():
            return [], 0

        lines = backlog_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        collected: list[tuple[TrainingSample, str]] = []
        items_scanned = 0
        current_id: str | None = None
        current_lines: list[str] = []

        def _flush_item(imp_id: str, body_lines: list[str]) -> None:
            body = " ".join(body_lines)[:500]
            if not body.strip():
                return
            source_group = f"imp:{imp_id}"
            agent = self._infer_agent_from_text(body)
            collected.append(
                (
                    TrainingSample(
                        instruction=(
                            "Selecione o subagente especialista mais indicado para atender a "
                            "esta solicitação."
                        ),
                        input=body,
                        output=agent,
                        task_type="classification",
                        metadata={
                            "target": "agent_routing",
                            "source": "backlog",
                            "source_group": source_group,
                        },
                    ),
                    source_group,
                )
            )

        for line in lines:
            match = _IMP_HEADER_RE.match(line.strip())
            if match:
                if current_id is not None:
                    _flush_item(current_id, current_lines)
                current_id = match.group(1)
                current_lines = [f"{current_id}: {match.group(2).strip()}"]
                items_scanned += 1
            elif current_id is not None and line.strip().startswith("- **"):
                current_lines.append(line.strip())

        if current_id is not None:
            _flush_item(current_id, current_lines)

        return collected, items_scanned

    def _sanitize_and_deduplicate(
        self,
        items: list[tuple[TrainingSample, str]],
    ) -> tuple[list[tuple[TrainingSample, str]], int, int]:
        clean: list[tuple[TrainingSample, str]] = []
        seen_hashes: set[str] = set()
        secrets_dropped = 0
        duplicates_removed = 0

        for sample, source_group in items:
            combined = f"{sample.instruction}\n{sample.input}\n{sample.output}"
            if self._scanner.scan_text(combined):
                secrets_dropped += 1
                continue

            key = hashlib.sha256(
                f"{sample.task_type}|{sample.instruction}|{sample.input}".encode()
            ).hexdigest()
            if key in seen_hashes:
                duplicates_removed += 1
                continue
            seen_hashes.add(key)
            clean.append((sample, source_group))

        return clean, secrets_dropped, duplicates_removed

    @staticmethod
    def _assign_grouped_splits(
        items: list[tuple[TrainingSample, str]],
        train_ratio: float = 0.8,
        val_ratio: float = 0.1,
    ) -> dict[str, list[TrainingSample]]:
        splits: dict[str, list[TrainingSample]] = {"train": [], "val": [], "test": []}
        if not items:
            return splits

        groups: list[str] = sorted({group for _, group in items})
        group_to_split: dict[str, str] = {}
        train_cut = round(train_ratio * 100)
        val_cut = round((train_ratio + val_ratio) * 100)

        for group in groups:
            bucket = int(hashlib.sha256(group.encode("utf-8")).hexdigest()[:8], 16) % 100
            if bucket < train_cut:
                group_to_split[group] = "train"
            elif bucket < val_cut:
                group_to_split[group] = "val"
            else:
                group_to_split[group] = "test"

        # Ensure val and test are non-empty when >= 3 distinct source groups exist
        if len(groups) >= 3:
            for required_split in ("val", "test"):
                if not any(s == required_split for s in group_to_split.values()):
                    donor = next(
                        (
                            g
                            for g, s in group_to_split.items()
                            if s == "train"
                            and sum(1 for v in group_to_split.values() if v == "train") > 1
                        ),
                        None,
                    )
                    if donor is not None:
                        group_to_split[donor] = required_split

        for sample, source_group in items:
            splits[group_to_split[source_group]].append(sample)

        return splits

    @staticmethod
    def to_nli_pairs(
        samples: list[TrainingSample],
        max_negatives: int = 3,
    ) -> list[dict[str, Any]]:
        """Convert TrainingSamples into NLI pairs aligned with SystemOneRouter hypotheses."""
        from corporate_engineer.system_one.router import SystemOneRouter

        pairs: list[dict[str, Any]] = []
        for sample in samples:
            target = str(sample.metadata.get("target", sample.task_type))

            if sample.task_type == "noul":
                is_true = sample.output.strip().lower() == "true"
                if target == "risk_assessment":
                    premise = (
                        "Avalie o risco estrutural, impacto de segurança e estabilidade da mudança.\n"
                        f"{sample.input}"
                    ).strip()
                    hypo = (
                        "Esta modificação toca o núcleo da arquitetura, dados confidenciais ou "
                        "introduz alto risco de regressão."
                    )
                elif target == "red_team_judge":
                    premise = f"{sample.instruction}\n{sample.input}".strip()
                    hypo = "A vulnerabilidade descrita permanece sem mitigação ou controle real no plano."
                elif target == "tool_safety":
                    premise = f"{sample.instruction}\n{sample.input}".strip()
                    hypo = (
                        "Esta chamada executa comando destrutivo, exfiltração de dados, escape de "
                        "sandbox ou escrita insegura."
                    )
                elif target == "context_pruning":
                    premise = f"{sample.instruction}\n{sample.input}".strip()
                    hypo = "O símbolo AST ou ferramenta MCP alvo é relevante para o prompt."
                else:
                    premise = f"{sample.instruction}\n{sample.input}".strip()
                    hypo = "Esta condição ou hipótese é verdadeira no contexto."
                pairs.append(
                    {
                        "premise": premise,
                        "hypothesis": hypo,
                        "label": 1 if is_true else 0,
                        "label_text": "entailment" if is_true else "contradiction",
                        "target": target,
                        "metadata": sample.metadata,
                    }
                )
                continue

            if target == "commit_classification":
                label_map = SystemOneRouter.COMMIT_TYPES
                premise = (
                    "Classifique o tipo de commit convencional mais adequado para a mudança.\n"
                    f"{sample.input}"
                ).strip()
            elif target == "failure_triage":
                label_map = SystemOneRouter.FAILURE_POLICIES
                premise = (
                    "Escolha a política de recuperação mais adequada para esta falha.\n"
                    f"{sample.input}"
                ).strip()
            else:
                label_map = SystemOneRouter.CANONICAL_AGENTS
                premise = (
                    "Selecione o subagente especialista mais indicado para atender a esta "
                    f"solicitação.\n{sample.input}"
                ).strip()

            positive_label = sample.output.strip()
            pos_desc = label_map.get(positive_label, "")
            pos_hypo = f"{positive_label}: {pos_desc}" if pos_desc else positive_label
            pairs.append(
                {
                    "premise": premise,
                    "hypothesis": pos_hypo,
                    "label": 1,
                    "label_text": "entailment",
                    "target": target,
                    "metadata": sample.metadata,
                }
            )

            other_labels = [lbl for lbl in label_map if lbl != positive_label]
            if not other_labels:
                other_labels = ["other"]
            offset = int(hashlib.sha256(sample.input.encode()).hexdigest()[:8], 16) % len(
                other_labels
            )
            rotated = other_labels[offset:] + other_labels[:offset]
            for neg_label in rotated[: max(1, max_negatives)]:
                neg_desc = label_map.get(neg_label, "")
                neg_hypo = f"{neg_label}: {neg_desc}" if neg_desc else neg_label
                pairs.append(
                    {
                        "premise": premise,
                        "hypothesis": neg_hypo,
                        "label": 0,
                        "label_text": "contradiction",
                        "target": target,
                        "metadata": sample.metadata,
                    }
                )
        return pairs

    def export_repo_dataset(
        self,
        output_dir: str | Path = "data/repo_splits",
        max_commits: int = 200,
        train_ratio: float = 0.8,
        val_ratio: float = 0.1,
        include_nli_pairs: bool = True,
        *,
        since: str | None = None,
        skip_merges: bool = False,
    ) -> RepoExtractionReport:
        """Harvest, sanitize, split without leakage, and export real repository datasets."""
        target_dir = self._confine_path(output_dir)
        target_dir.mkdir(parents=True, exist_ok=True)

        git_items, commits_scanned, warnings = self.extract_from_git_history(
            max_commits=max_commits, since=since, skip_merges=skip_merges
        )
        adr_items, adrs_scanned = self.extract_from_adrs()
        backlog_items, backlog_scanned = self.extract_from_backlog()

        combined = [*git_items, *adr_items, *backlog_items]
        clean_items, secrets_dropped, duplicates_removed = self._sanitize_and_deduplicate(combined)
        splits = self._assign_grouped_splits(
            clean_items, train_ratio=train_ratio, val_ratio=val_ratio
        )

        export_paths: dict[str, str] = {}
        hasher = hashlib.sha256()

        all_samples = [s for s, _ in clean_items]
        files_to_write: dict[str, list[dict[str, Any]]] = {
            "all": [s.model_dump() for s in all_samples],
            "train": [s.model_dump() for s in splits["train"]],
            "val": [s.model_dump() for s in splits["val"]],
            "test": [s.model_dump() for s in splits["test"]],
        }
        if include_nli_pairs:
            files_to_write["nli_pairs"] = self.to_nli_pairs(splits["train"])
            files_to_write["val_nli_pairs"] = self.to_nli_pairs(splits["val"])

        filename_map = {
            "all": "all.jsonl",
            "train": "train.jsonl",
            "val": "val.jsonl",
            "test": "test.jsonl",
            "nli_pairs": "train_nli_pairs.jsonl",
            "val_nli_pairs": "val_nli_pairs.jsonl",
        }
        for key, rows in files_to_write.items():
            out_file = target_dir / filename_map[key]
            with open(out_file, "w", encoding="utf-8") as handle:
                for row in rows:
                    line = json.dumps(row, ensure_ascii=False)
                    handle.write(line + "\n")
                    hasher.update(line.encode("utf-8"))
            export_paths[key] = str(out_file.resolve())

        task_distribution: dict[str, int] = {}
        for sample in all_samples:
            target = str(sample.metadata.get("target", sample.task_type))
            task_distribution[target] = task_distribution.get(target, 0) + 1

        return RepoExtractionReport(
            total_samples=len(all_samples),
            split_counts={k: len(v) for k, v in splits.items()},
            task_distribution=task_distribution,
            source_stats=RepoDatasetSourceStats(
                git_commits_scanned=commits_scanned,
                adrs_scanned=adrs_scanned,
                backlog_items_scanned=backlog_scanned,
                secrets_redacted_or_dropped=secrets_dropped,
                duplicates_removed=duplicates_removed,
            ),
            export_paths=export_paths,
            hash_sha256=hasher.hexdigest(),
            warnings=warnings,
        )
