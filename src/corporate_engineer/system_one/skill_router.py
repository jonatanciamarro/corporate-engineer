"""
System-One Skill Router (IMP-0051 / ADR-045).
Indexes DAILY (.agents/skills) and LIBRARY (.agents/skills-library) SKILL.md frontmatter
and routes a prompt to the top-k most relevant skills using a lexical fast-guard with
selective System-One (NLI) reranking — mirroring the ADR-043 hybrid pattern.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import TYPE_CHECKING

from corporate_engineer.models import SkillRouteCandidate, SkillRouteReport

if TYPE_CHECKING:  # pragma: no cover - import for typing only
    from corporate_engineer.system_one.active_learning import (
        SystemOneActiveLearningRecorder,
    )
    from corporate_engineer.system_one.base import SystemOneEngine

logger = logging.getLogger(__name__)

__all__ = ["SystemOneSkillRouter"]

_TOKEN_PATTERN = re.compile(r"[a-z0-9]{3,}")
_NAME_SCORE_WEIGHT = 2.0


class SystemOneSkillRouter:
    """Top-k skill routing with lexical fast-guard and selective semantic rerank."""

    DAILY_DIR: Path = Path(".agents") / "skills"
    LIBRARY_DIR: Path = Path(".agents") / "skills-library"
    SEMANTIC_CANDIDATE_CAP = 12

    def __init__(
        self,
        workspace_root: str | Path = ".",
        engine: SystemOneEngine | None = None,
        learning_recorder: SystemOneActiveLearningRecorder | None = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self._engine = engine
        self._learning_recorder = learning_recorder
        self._index_cache: list[SkillRouteCandidate] | None = None

    # ------------------------------------------------------------------ indexing

    @staticmethod
    def _parse_frontmatter(skill_md: Path) -> tuple[str, str] | None:
        """Extract (name, description) from the SKILL.md YAML frontmatter block."""
        try:
            head = skill_md.read_text(encoding="utf-8", errors="ignore")[:2048]
        except OSError:
            return None
        lines = head.splitlines()
        if not lines or lines[0].strip() != "---":
            return None
        name = ""
        description = ""
        for line in lines[1:]:
            stripped = line.strip()
            if stripped == "---":
                break
            if stripped.startswith("name:") and not name:
                name = stripped.split(":", 1)[1].strip().strip("'\"")
            elif stripped.startswith("description:") and not description:
                description = stripped.split(":", 1)[1].strip().strip("'\"")
        if not name:
            return None
        return name, description

    def _index_skills(self, include_library: bool = True) -> list[SkillRouteCandidate]:
        """Index SKILL.md frontmatter across buckets (cached per instance)."""
        if self._index_cache is not None and include_library:
            return self._index_cache
        candidates: list[SkillRouteCandidate] = []
        buckets: list[tuple[Path, str]] = [(self.workspace_root / self.DAILY_DIR, "DAILY")]
        if include_library:
            buckets.append((self.workspace_root / self.LIBRARY_DIR, "LIBRARY"))
        for bucket_dir, bucket in buckets:
            if not bucket_dir.is_dir():
                continue
            for skill_md in sorted(bucket_dir.glob("*/SKILL.md")):
                parsed = self._parse_frontmatter(skill_md)
                if parsed is None:
                    continue
                name, description = parsed
                candidates.append(
                    SkillRouteCandidate(
                        name=name,
                        bucket=bucket,
                        description=description,
                        path=skill_md.parent.relative_to(self.workspace_root).as_posix(),
                        score=0.0,
                        engine_name="lexical",
                    )
                )
        if include_library:
            self._index_cache = candidates
        return candidates

    # ------------------------------------------------------------------ scoring

    @staticmethod
    def _lexical_score(prompt_tokens: set[str], candidate: SkillRouteCandidate) -> float:
        """Score = 2 * name-token hits + description-token hits (fast-guard)."""
        text_tokens = set(_TOKEN_PATTERN.findall(candidate.name.lower()))
        text_tokens |= set(_TOKEN_PATTERN.findall(candidate.description.lower()))
        hits = prompt_tokens & text_tokens
        if not hits:
            return 0.0
        name_tokens = set(_TOKEN_PATTERN.findall(candidate.name.lower()))
        name_hits = len(hits & name_tokens)
        return _NAME_SCORE_WEIGHT * name_hits + (len(hits) - name_hits)

    def _ensure_engine(self) -> SystemOneEngine | None:
        """Lazily materialize the default ONNX-backed engine only when rerank is needed."""
        if self._engine is None:
            from corporate_engineer.system_one.nli_engine import ONNXNLIDecisionEngine

            self._engine = ONNXNLIDecisionEngine(fallback_to_heuristic=True)
        return self._engine

    def _record_learning(self, confidence: float, engine_name: str, state: str) -> None:
        """Best-effort low-confidence capture; failures never break routing."""
        if self._learning_recorder is None:
            return
        try:
            self._learning_recorder.record(
                decision_type="choice",
                target="skill_route",
                confidence=confidence,
                engine_name=engine_name,
                state=state,
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Active learning recording failed for skill_route: %s", exc)

    def route_top_k(
        self,
        prompt: str,
        k: int = 3,
        include_library: bool = True,
        semantic_rerank: bool = True,
    ) -> SkillRouteReport:
        """Return the top-k skills for a prompt (lexical fast-guard + selective NLI)."""
        cleaned_prompt = " ".join(prompt.split()).strip()
        prompt_tokens = set(_TOKEN_PATTERN.findall(cleaned_prompt.lower()))
        candidates = self._index_skills(include_library=include_library)

        scored: list[tuple[float, SkillRouteCandidate]] = [
            (self._lexical_score(prompt_tokens, candidate), candidate) for candidate in candidates
        ]
        scored.sort(key=lambda item: (-item[0], item[1].name))

        top_score = scored[0][0] if scored else 0.0
        engine_name = "lexical"
        fallback_reason: str | None = None

        if semantic_rerank and scored and top_score == 0.0:
            engine = self._ensure_engine()
            if engine is not None:
                rerank_pool = scored[: self.SEMANTIC_CANDIDATE_CAP]
                choices = {c.name: (c.description or c.name) for _, c in rerank_pool}
                try:
                    decision = engine.decide_choice(
                        state=cleaned_prompt,
                        choices=choices,
                        instructions="Selecione a skill mais útil para atender a este pedido.",
                    )
                    reranked: list[tuple[float, SkillRouteCandidate]] = [
                        (
                            float(decision.probabilities.get(c.name, 0.0)) * 10.0,
                            c,
                        )
                        for _, c in rerank_pool
                    ]
                    reranked.sort(key=lambda item: (-item[0], item[1].name))
                    tail_start = len(rerank_pool)
                    rest = scored[tail_start:]
                    scored = reranked + rest
                    engine_name = decision.engine_name
                    fallback_reason = decision.fallback_reason
                    self._record_learning(decision.confidence, decision.engine_name, cleaned_prompt)
                except (RuntimeError, ValueError, TypeError, OSError, AttributeError) as exc:
                    fallback_reason = f"semantic rerank failed ({type(exc).__name__}): {exc}"
                    logger.debug("Skill semantic rerank fell back to lexical: %s", exc)

        top = [
            candidate.model_copy(update={"score": float(score), "engine_name": engine_name})
            for score, candidate in scored[: max(1, k)]
        ]
        return SkillRouteReport(
            prompt=cleaned_prompt,
            candidates=top,
            total_indexed=len(candidates),
            engine_name=engine_name,
            fallback_reason=fallback_reason,
        )
