"""Decision layer (System-One NLI) built on the ONNX runtime plumbing (IMP-0073 / ADR-061).

The runtime surface is re-exported from ``nli_runtime`` to keep the historical
``from corporate_engineer.system_one.nli_engine import X`` contract.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from corporate_engineer.models import (
    ChoiceDecision,
    NoulDecision,
    ScoreDecision,
    SystemOneReport,
)
from corporate_engineer.system_one.base import SystemOneEngine
from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
from corporate_engineer.system_one.nli_runtime import (
    _DEFAULT_MODEL_CANDIDATES,
    _ONNX_CACHE_LOCK,
    _ONNX_RUNTIME_CACHE,
    _CausalLMVocabError,
    _create_onnx_session,
    _detect_causallm_config_mismatch,
    _infer_onnx_action_required,
    _is_onnx_cache_enabled,
    _ONNXRuntimeMixin,
    _resolve_default_model_path,
    _sigmoid,
    _softmax,
    _unwrap_logits,
    clear_onnx_runtime_cache,
)
from corporate_engineer.telemetry.fallback import (
    emit_fallback_event,
    register_windows_dll_directories,
)

__all__ = [
    "_DEFAULT_MODEL_CANDIDATES",
    "_ONNX_CACHE_LOCK",
    "_ONNX_RUNTIME_CACHE",
    "ONNXNLIDecisionEngine",
    "_CausalLMVocabError",
    "_create_onnx_session",
    "_detect_causallm_config_mismatch",
    "_infer_onnx_action_required",
    "_is_onnx_cache_enabled",
    "_resolve_default_model_path",
    "_sigmoid",
    "_softmax",
    "_unwrap_logits",
    "clear_onnx_runtime_cache",
]


class ONNXNLIDecisionEngine(SystemOneEngine, _ONNXRuntimeMixin):
    def __init__(
        self,
        model_path: str | Path | None = None,
        fallback_to_heuristic: bool = True,
        session: Any | None = None,
        tokenizer: Any | None = None,
        allow_causal_lm_scoring: bool = False,
        workspace_root: Path | str | None = None,
    ) -> None:
        self.model_path = _resolve_default_model_path(model_path, search_root=workspace_root)
        self.fallback_to_heuristic = fallback_to_heuristic
        self.allow_causal_lm_scoring = allow_causal_lm_scoring
        self._heuristic = HeuristicDecisionEngine()
        self._lock = threading.RLock()
        self._session: Any | None = session
        self._tokenizer: Any | None = tokenizer
        self._allow_disk_config: bool = (model_path is not None) or (session is None)
        self._id2label: dict[int, str] | None = None
        self._id2label_loaded: bool = False
        self._import_error: str | None = None
        self._onnx_available = self._check_availability()

    def _check_availability(self) -> bool:
        if self._session is not None and self._tokenizer is not None:
            return True
        register_windows_dll_directories()
        try:
            import onnxruntime  # type: ignore[import-untyped,unused-ignore] # noqa: F401

            self._import_error = None
            return True
        except (ImportError, RuntimeError, AttributeError, OSError) as exc:
            self._import_error = f"{type(exc).__name__}: {exc}"
            return False

    def _emit_fallback(self, reason: str) -> None:
        emit_fallback_event(
            component="system_one.onnx",
            primary="onnx-nli",
            fallback="heuristic-fallback",
            reason=reason,
            action_required=_infer_onnx_action_required(reason),
        )

    def is_available(self) -> bool:
        """Indica se o runtime ONNX (ou sessão/tokenizer injetados) está disponível."""
        return (self._session is not None and self._tokenizer is not None) or self._onnx_available

    def has_model(self) -> bool:
        """Verifica se o artefato de pesos ONNX existe e o runtime está disponível."""
        if self._session is not None and self._tokenizer is not None:
            return True
        return self._onnx_available and self.model_path.exists()

    def _score_causal_candidates(
        self,
        session: Any,
        tokenizer: Any,
        prompt: str,
        candidates: list[str],
    ) -> dict[str, float]:
        """Score CausalLM next-token logits strictly over candidate token IDs."""
        input_ids, attention_mask, token_type_ids = self._encode_pair(tokenizer, prompt, "Answer:")
        feed = self._build_feed_dict(session, input_ids, attention_mask, token_type_ids)
        outputs = session.run(None, feed)
        vocab_logits = _unwrap_logits(outputs[0])
        if len(vocab_logits) <= 1000:
            raise ValueError("Expected CausalLM vocab logits (>1000) for causal scoring.")

        candidate_logits: list[float] = []
        valid_candidates: list[str] = []
        for cand in candidates:
            tok_id = self._encode_candidate_token_id(tokenizer, cand)
            if tok_id is not None and 0 <= tok_id < len(vocab_logits):
                valid_candidates.append(cand)
                candidate_logits.append(vocab_logits[tok_id])

        if not valid_candidates:
            uniform = round(1.0 / max(len(candidates), 1), 4)
            return {c: uniform for c in candidates}

        probs = _softmax(candidate_logits)
        result = {c: round(p, 4) for c, p in zip(valid_candidates, probs, strict=True)}
        for c in candidates:
            result.setdefault(c, 0.0)
        return result

    def _decide_choice_detailed(
        self,
        state: str,
        choices: list[str] | dict[str, str],
        instructions: str | None = None,
    ) -> tuple[ChoiceDecision, bool, str | None]:
        runtime, load_reason = self._resolve_runtime()
        choice_dict = choices if isinstance(choices, dict) else {c: c for c in choices}
        if runtime is None or not choice_dict:
            reason = load_reason or "Empty choice criteria; fell back to heuristic engine"
            self._emit_fallback(reason)
            dec = self._heuristic.decide_choice(state, choices, instructions).model_copy(
                update={"engine_name": "heuristic-fallback", "fallback_reason": reason}
            )
            return dec, False, reason

        session, tokenizer = runtime
        premise = f"{instructions}\n{state}" if instructions else state
        try:
            keys = list(choice_dict.keys())
            hypotheses = [
                f"{key}: {choice_dict[key]}" if choice_dict[key] != key else key for key in keys
            ]
            scored = self._score_pairs_batch(session, tokenizer, premise, hypotheses)
            raw_scores = {
                key: logit_score for key, (logit_score, _) in zip(keys, scored, strict=True)
            }

            probs_list = _softmax([raw_scores[k] for k in keys])
            probabilities = {k: round(p, 4) for k, p in zip(keys, probs_list, strict=True)}
            best_choice = max(probabilities.items(), key=lambda item: item[1])
            return (
                ChoiceDecision(
                    choice=best_choice[0],
                    confidence=float(best_choice[1]),
                    probabilities=probabilities,
                    rationale=f"ONNX NLI logit inference for choice '{best_choice[0]}'",
                    engine_name="onnx-nli",
                    fallback_reason=None,
                ),
                True,
                None,
            )
        except _CausalLMVocabError as exc:
            if self.allow_causal_lm_scoring:
                probabilities = self._score_causal_candidates(
                    session, tokenizer, premise, list(choice_dict.keys())
                )
                best_choice = max(probabilities.items(), key=lambda item: item[1])
                return (
                    ChoiceDecision(
                        choice=best_choice[0],
                        confidence=float(best_choice[1]),
                        probabilities=probabilities,
                        rationale=f"ONNX CausalLM target-token scoring for '{best_choice[0]}'",
                        engine_name="onnx-causal-lm",
                        fallback_reason=None,
                    ),
                    True,
                    None,
                )
            if self.fallback_to_heuristic:
                reason = f"ONNX NLI inference error ({type(exc).__name__}): {exc}"
                self._emit_fallback(reason)
                dec = self._heuristic.decide_choice(state, choices, instructions).model_copy(
                    update={"engine_name": "heuristic-fallback", "fallback_reason": reason}
                )
                return dec, False, reason
            raise
        except Exception as exc:
            if self.fallback_to_heuristic:
                reason = f"ONNX NLI inference error ({type(exc).__name__}): {exc}"
                self._emit_fallback(reason)
                dec = self._heuristic.decide_choice(state, choices, instructions).model_copy(
                    update={"engine_name": "heuristic-fallback", "fallback_reason": reason}
                )
                return dec, False, reason
            raise

    def _decide_choice_with_source(
        self,
        state: str,
        choices: list[str] | dict[str, str],
        instructions: str | None = None,
    ) -> tuple[ChoiceDecision, bool]:
        decision, used_onnx, _ = self._decide_choice_detailed(state, choices, instructions)
        return decision, used_onnx

    def _decide_noul_detailed(
        self,
        state: str,
        hypothesis: str,
        instructions: str | None = None,
    ) -> tuple[NoulDecision, bool, str | None]:
        runtime, load_reason = self._resolve_runtime()
        if runtime is None:
            reason = load_reason or "ONNX NLI runtime unavailable"
            self._emit_fallback(reason)
            dec = self._heuristic.decide_noul(state, hypothesis, instructions).model_copy(
                update={"engine_name": "heuristic-fallback", "fallback_reason": reason}
            )
            return dec, False, reason

        session, tokenizer = runtime
        premise = f"{instructions}\n{state}" if instructions else state
        try:
            _, entailment_prob = self._score_pair(session, tokenizer, premise, hypothesis)
            prob = round(max(0.0, min(1.0, entailment_prob)), 4)
            return (
                NoulDecision(
                    decision=prob >= 0.5,
                    probability=prob,
                    rationale=f"ONNX NLI entailment inference (prob={prob:.2f})",
                    engine_name="onnx-nli",
                    fallback_reason=None,
                ),
                True,
                None,
            )
        except _CausalLMVocabError as exc:
            if self.allow_causal_lm_scoring:
                probs = self._score_causal_candidates(
                    session, tokenizer, f"{premise}\nHypothesis: {hypothesis}", ["True", "False"]
                )
                prob = round(max(0.0, min(1.0, probs.get("True", 0.5))), 4)
                return (
                    NoulDecision(
                        decision=prob >= 0.5,
                        probability=prob,
                        rationale=f"ONNX CausalLM target-token inference (prob={prob:.2f})",
                        engine_name="onnx-causal-lm",
                        fallback_reason=None,
                    ),
                    True,
                    None,
                )
            if self.fallback_to_heuristic:
                reason = f"ONNX NLI inference error ({type(exc).__name__}): {exc}"
                self._emit_fallback(reason)
                dec = self._heuristic.decide_noul(state, hypothesis, instructions).model_copy(
                    update={"engine_name": "heuristic-fallback", "fallback_reason": reason}
                )
                return dec, False, reason
            raise
        except Exception as exc:
            if self.fallback_to_heuristic:
                reason = f"ONNX NLI inference error ({type(exc).__name__}): {exc}"
                self._emit_fallback(reason)
                dec = self._heuristic.decide_noul(state, hypothesis, instructions).model_copy(
                    update={"engine_name": "heuristic-fallback", "fallback_reason": reason}
                )
                return dec, False, reason
            raise

    def _decide_noul_with_source(
        self,
        state: str,
        hypothesis: str,
        instructions: str | None = None,
    ) -> tuple[NoulDecision, bool]:
        decision, used_onnx, _ = self._decide_noul_detailed(state, hypothesis, instructions)
        return decision, used_onnx

    def _decide_score_detailed(
        self,
        state: str,
        rubric: list[str] | dict[str, Any],
        instructions: str | None = None,
    ) -> tuple[ScoreDecision, bool, str | None]:
        runtime, load_reason = self._resolve_runtime()
        rubric_list = rubric if isinstance(rubric, list) else list(rubric.keys())
        if runtime is None or not rubric_list:
            reason = load_reason or "Empty rubric criteria; fell back to heuristic engine"
            self._emit_fallback(reason)
            dec = self._heuristic.decide_score(state, rubric, instructions).model_copy(
                update={"engine_name": "heuristic-fallback", "fallback_reason": reason}
            )
            return dec, False, reason

        session, tokenizer = runtime
        premise = f"{instructions}\n{state}" if instructions else state
        try:
            hypotheses = [f"Level: {level}" for level in rubric_list]
            scored = self._score_pairs_batch(session, tokenizer, premise, hypotheses)
            raw_scores = [logit_score for logit_score, _ in scored]

            probs = _softmax(raw_scores)
            best_idx = max(range(len(probs)), key=lambda i: probs[i])
            level_name = str(rubric_list[best_idx])
            return (
                ScoreDecision(
                    score=best_idx,
                    level=level_name,
                    confidence=round(probs[best_idx], 4),
                    rationale=f"ONNX NLI rubric scoring assigned '{level_name}'",
                    engine_name="onnx-nli",
                    fallback_reason=None,
                ),
                True,
                None,
            )
        except _CausalLMVocabError as exc:
            if self.allow_causal_lm_scoring:
                level_strs = [str(lv) for lv in rubric_list]
                prob_map = self._score_causal_candidates(session, tokenizer, premise, level_strs)
                best_idx = max(
                    range(len(level_strs)), key=lambda i: prob_map.get(level_strs[i], 0.0)
                )
                level_name = level_strs[best_idx]
                return (
                    ScoreDecision(
                        score=best_idx,
                        level=level_name,
                        confidence=round(prob_map.get(level_name, 0.0), 4),
                        rationale=f"ONNX CausalLM rubric scoring assigned '{level_name}'",
                        engine_name="onnx-causal-lm",
                        fallback_reason=None,
                    ),
                    True,
                    None,
                )
            if self.fallback_to_heuristic:
                reason = f"ONNX NLI inference error ({type(exc).__name__}): {exc}"
                self._emit_fallback(reason)
                dec = self._heuristic.decide_score(state, rubric, instructions).model_copy(
                    update={"engine_name": "heuristic-fallback", "fallback_reason": reason}
                )
                return dec, False, reason
            raise
        except Exception as exc:
            if self.fallback_to_heuristic:
                reason = f"ONNX NLI inference error ({type(exc).__name__}): {exc}"
                self._emit_fallback(reason)
                dec = self._heuristic.decide_score(state, rubric, instructions).model_copy(
                    update={"engine_name": "heuristic-fallback", "fallback_reason": reason}
                )
                return dec, False, reason
            raise

    def _decide_score_with_source(
        self,
        state: str,
        rubric: list[str] | dict[str, Any],
        instructions: str | None = None,
    ) -> tuple[ScoreDecision, bool]:
        decision, used_onnx, _ = self._decide_score_detailed(state, rubric, instructions)
        return decision, used_onnx

    def decide_choice(
        self,
        state: str,
        choices: list[str] | dict[str, str],
        instructions: str | None = None,
    ) -> ChoiceDecision:
        decision, _ = self._decide_choice_with_source(state, choices, instructions)
        return decision

    def decide_noul(
        self,
        state: str,
        hypothesis: str,
        instructions: str | None = None,
    ) -> NoulDecision:
        decision, _ = self._decide_noul_with_source(state, hypothesis, instructions)
        return decision

    def decide_score(
        self,
        state: str,
        rubric: list[str] | dict[str, Any],
        instructions: str | None = None,
    ) -> ScoreDecision:
        decision, _ = self._decide_score_with_source(state, rubric, instructions)
        return decision

    def evaluate(
        self,
        state: str,
        questions: dict[str, Any],
    ) -> SystemOneReport:
        import time

        start_time = time.perf_counter()
        choices: dict[str, ChoiceDecision] = {}
        nouls: dict[str, NoulDecision] = {}
        scores: dict[str, ScoreDecision] = {}

        suggested_agent: str | None = None
        risk_level = "LOW"
        requires_human_approval = False

        any_onnx = False
        any_fallback = False
        fallback_reasons: list[str] = []

        if not questions:
            runtime, load_reason = self._resolve_runtime()
            any_onnx = runtime is not None
            any_fallback = runtime is None
            if any_fallback:
                reason = (
                    load_reason or "ONNX NLI runtime unavailable; fell back to heuristic engine"
                )
                self._emit_fallback(reason)
                fallback_reasons.append(reason)

        for q_name, q_config in questions.items():
            q_type = str(q_config.get("type", "")).lower()
            instructions = q_config.get("instructions")

            if q_type == "choice":
                crit = q_config.get("criteria", q_config.get("choices", []))
                dec, used_onnx, fb_reason = self._decide_choice_detailed(
                    state, crit, instructions=instructions
                )
                choices[q_name] = dec
                any_onnx = any_onnx or used_onnx
                any_fallback = any_fallback or (not used_onnx)
                if fb_reason:
                    fallback_reasons.append(fb_reason)
                if q_name in ["agent", "target_agent", "subagent"]:
                    suggested_agent = dec.choice

            elif q_type == "noul":
                hypo = q_config.get("hypothesis", instructions or q_name)
                noul_dec, used_onnx, fb_reason = self._decide_noul_detailed(
                    state, hypo, instructions=instructions
                )
                nouls[q_name] = noul_dec
                any_onnx = any_onnx or used_onnx
                any_fallback = any_fallback or (not used_onnx)
                if fb_reason:
                    fallback_reasons.append(fb_reason)
                if q_name in ["requires_approval", "human_approval"] and noul_dec.decision:
                    requires_human_approval = True

            elif q_type == "score":
                rubric = q_config.get("rubric", q_config.get("criteria", []))
                score_dec, used_onnx, fb_reason = self._decide_score_detailed(
                    state, rubric, instructions=instructions
                )
                scores[q_name] = score_dec
                any_onnx = any_onnx or used_onnx
                any_fallback = any_fallback or (not used_onnx)
                if fb_reason:
                    fallback_reasons.append(fb_reason)
                if q_name in ["risk", "risk_level"]:
                    if score_dec.score >= 2:
                        risk_level = "HIGH"
                    elif score_dec.score == 1:
                        risk_level = "MEDIUM"

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        is_real_onnx = any_onnx and not any_fallback
        used_engines = (
            {d.engine_name for d in choices.values()}
            | {d.engine_name for d in nouls.values()}
            | {d.engine_name for d in scores.values()}
        )
        if is_real_onnx:
            engine_name = (
                "onnx-causal-lm"
                if ("onnx-causal-lm" in used_engines and "onnx-nli" not in used_engines)
                else "onnx-nli"
            )
        else:
            engine_name = "heuristic-fallback"
        fallback_reason: str | None = (
            None
            if is_real_onnx
            else (
                "; ".join(dict.fromkeys(fallback_reasons))
                or "ONNX NLI runtime unavailable; fell back to heuristic engine"
            )
        )

        return SystemOneReport(
            task=state[:120],
            engine_name=engine_name,
            fallback_reason=fallback_reason,
            duration_ms=duration_ms,
            choices=choices,
            nouls=nouls,
            scores=scores,
            suggested_agent=suggested_agent,
            risk_level=risk_level,
            requires_human_approval=requires_human_approval,
        )
