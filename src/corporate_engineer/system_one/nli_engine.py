"""
ONNX Runtime and NLI-based implementation of SystemOneEngine (IMP-0013 / IMP-0014 / ADR-013).
Calculates continuous calibrated probabilities via Natural Language Inference with lazy-loading & fallback.
"""

from __future__ import annotations

import json
import logging
import math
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
from corporate_engineer.telemetry.fallback import (
    emit_fallback_event,
    register_windows_dll_directories,
)

logger = logging.getLogger(__name__)

_DEFAULT_MODEL_CANDIDATES: tuple[Path, ...] = (
    Path("models/model_int8.onnx"),
    Path("models/model.onnx"),
    Path("models/qwen_int8_onnx/model.onnx"),
)


class _CausalLMVocabError(ValueError):
    """Raised when an ONNX model exposes an uncalibrated CausalLM vocab head."""


def _resolve_default_model_path(
    model_path: str | Path | None, search_root: Path | str | None = None
) -> Path:
    """Resolve explicit model_path or auto-discover default ONNX model artifacts.

    ``search_root`` lets callers dispatched from a nested directory (hooks, MCP
    plugin) resolve ``models/`` against the workspace root instead of the CWD.
    When omitted the historical CWD-relative behavior is preserved.
    """
    if model_path is not None:
        return Path(model_path)
    if search_root is not None:
        root = Path(search_root).resolve()
        for candidate in _DEFAULT_MODEL_CANDIDATES:
            resolved = root / candidate
            if resolved.exists():
                return resolved
    for candidate in _DEFAULT_MODEL_CANDIDATES:
        if candidate.exists():
            return candidate
    return _DEFAULT_MODEL_CANDIDATES[0]


def _detect_causallm_config_mismatch(model_path: Path) -> str | None:
    """Detect uncalibrated CausalLM vocab heads via adjacent config.json before loading weights."""
    config_path = model_path.parent / "config.json"
    if not config_path.is_file():
        return None
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    archs = [str(a) for a in (data.get("architectures") or [])]
    vocab_size = int(data.get("vocab_size") or 0)
    if archs and all("CausalLM" in a for a in archs) and vocab_size > 1000:
        return (
            f"ONNX model '{model_path}' declares CausalLM vocab architecture "
            f"({archs[0]}, vocab_size={vocab_size}), not a calibrated NLI classification head"
        )
    return None


def _infer_onnx_action_required(reason: str) -> str:
    """Derive actionable remediation guidance from an ONNX fallback reason."""
    lowered = reason.lower()
    if "tokenizer.json" in lowered:
        return "Generate or place tokenizer.json in the ONNX model directory"
    if "causallm" in lowered:
        return "Export fine-tuned NLI/classification ONNX weights to models/model_int8.onnx"
    if "onnxruntime" in lowered:
        return "Install onnxruntime and required C++/system runtime dependencies in .venv"
    if "not found" in lowered or "missing" in lowered:
        return "Place ONNX weights at models/model_int8.onnx or models/model.onnx"
    return "Verify ONNX model inputs, tensor shapes, and runtime compatibility"


def _softmax(values: list[float]) -> list[float]:
    if not values:
        return []
    max_val = max(values)
    exps = [math.exp(max(-50.0, min(50.0, v - max_val))) for v in values]
    total = sum(exps) or 1.0
    return [v / total for v in exps]


def _sigmoid(value: float) -> float:
    clamped = max(-50.0, min(50.0, value))
    return 1.0 / (1.0 + math.exp(-clamped))


def _unwrap_logits(raw_output: Any) -> list[float]:
    data = raw_output.tolist() if hasattr(raw_output, "tolist") else raw_output
    while isinstance(data, (list, tuple)) and data and isinstance(data[0], (list, tuple)):
        # For 3D (batch, seq_len, vocab), pick the last token slice on sequence axis
        if (
            len(data) == 1
            and isinstance(data[0], (list, tuple))
            and data[0]
            and isinstance(data[0][0], (list, tuple))
        ):
            data = data[0][-1]
        else:
            data = data[0]
    if not isinstance(data, (list, tuple)):
        return [float(data)]
    return [float(x) for x in data]


_ONNX_CACHE_LOCK = threading.RLock()
_ONNX_RUNTIME_CACHE: dict[tuple[Any, ...], tuple[Any, Any, Any, Any]] = {}


def _is_onnx_cache_enabled() -> bool:
    """Return True unless CORP_DISABLE_ONNX_CACHE disables process-wide caching."""
    import os

    raw = os.environ.get("CORP_DISABLE_ONNX_CACHE", "").strip().lower()
    return raw not in {"1", "true", "yes"}


def clear_onnx_runtime_cache() -> None:
    """Clear the process-wide cached ONNX sessions and tokenizers cleanly."""
    with _ONNX_CACHE_LOCK:
        _ONNX_RUNTIME_CACHE.clear()


def _create_onnx_session(ort_mod: Any, ort_cls: Any, model_path: str) -> Any:
    """Instantiate InferenceSession with a 1-thread cap under xdist to avoid CPU thrashing."""
    import inspect
    import os

    if "PYTEST_XDIST_WORKER" in os.environ:
        session_opts_cls = getattr(ort_mod, "SessionOptions", None)
        if session_opts_cls is not None:
            has_sess_options = False
            try:
                has_sess_options = "sess_options" in inspect.signature(ort_cls).parameters
            except (TypeError, ValueError):
                has_sess_options = False
            if has_sess_options:
                opts = session_opts_cls()
                opts.intra_op_num_threads = 1
                opts.inter_op_num_threads = 1
                return ort_cls(model_path, sess_options=opts)
    return ort_cls(model_path)


class ONNXNLIDecisionEngine(SystemOneEngine):
    """Motor de decisão System One baseado em inferência de linguagem natural (NLI) via ONNX."""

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

    def _resolve_runtime(self) -> tuple[tuple[Any, Any] | None, str | None]:
        """Load ONNX session and tokenizer thread-safely, returning fallback reason if unavailable."""
        with self._lock:
            if self._session is not None and self._tokenizer is not None:
                return (self._session, self._tokenizer), None

            if not self._onnx_available:
                reason = (
                    f"onnxruntime dependency unavailable ({self._import_error})"
                    if self._import_error
                    else "onnxruntime dependency unavailable"
                )
                if not self.fallback_to_heuristic:
                    raise FileNotFoundError(
                        f"Modelo ONNX não encontrado em '{self.model_path}' "
                        "ou biblioteca onnxruntime indisponível."
                    )
                return None, reason

            if not self.model_path.exists():
                reason = f"ONNX model artifact not found at '{self.model_path}'"
                if not self.fallback_to_heuristic:
                    raise FileNotFoundError(
                        f"Modelo ONNX não encontrado em '{self.model_path}' "
                        "ou biblioteca onnxruntime indisponível."
                    )
                return None, reason

            mismatch = _detect_causallm_config_mismatch(self.model_path)
            if mismatch is not None:
                if not self.fallback_to_heuristic:
                    raise ValueError(mismatch)
                return None, mismatch

            try:
                use_global_cache = (
                    self._session is None and self._tokenizer is None and _is_onnx_cache_enabled()
                )
                if use_global_cache:
                    import onnxruntime as ort  # type: ignore[import-untyped,unused-ignore]

                    tokenizer_path = self.model_path.parent / "tokenizer.json"
                    if not tokenizer_path.exists():
                        raise FileNotFoundError(
                            f"ONNX tokenizer artifact not found at '{tokenizer_path}'."
                        )
                    from tokenizers import Tokenizer  # type: ignore[import-untyped,unused-ignore]

                    resolved_model = self.model_path.resolve()
                    resolved_tok = tokenizer_path.resolve()
                    model_stat = resolved_model.stat()
                    tok_stat = resolved_tok.stat()
                    ort_cls = ort.InferenceSession
                    tok_cls = Tokenizer
                    cache_key = (
                        str(resolved_model),
                        int(model_stat.st_size),
                        int(model_stat.st_mtime_ns),
                        str(resolved_tok),
                        int(tok_stat.st_size),
                        int(tok_stat.st_mtime_ns),
                        id(ort_cls),
                        id(tok_cls),
                    )
                    with _ONNX_CACHE_LOCK:
                        cached = _ONNX_RUNTIME_CACHE.get(cache_key)
                        if cached is not None and cached[2] is ort_cls and cached[3] is tok_cls:
                            self._session, self._tokenizer = cached[0], cached[1]
                        else:
                            session_obj = _create_onnx_session(ort, ort_cls, str(self.model_path))
                            tokenizer_obj = tok_cls.from_file(str(tokenizer_path))
                            _ONNX_RUNTIME_CACHE[cache_key] = (
                                session_obj,
                                tokenizer_obj,
                                ort_cls,
                                tok_cls,
                            )
                            self._session = session_obj
                            self._tokenizer = tokenizer_obj
                else:
                    if self._session is None:
                        import onnxruntime as ort  # type: ignore[import-untyped,unused-ignore]

                        self._session = _create_onnx_session(
                            ort, ort.InferenceSession, str(self.model_path)
                        )

                    if self._tokenizer is None:
                        tokenizer_path = self.model_path.parent / "tokenizer.json"
                        if not tokenizer_path.exists():
                            raise FileNotFoundError(
                                f"ONNX tokenizer artifact not found at '{tokenizer_path}'."
                            )
                        from tokenizers import (
                            Tokenizer,  # type: ignore[import-untyped,unused-ignore]
                        )

                        self._tokenizer = Tokenizer.from_file(str(tokenizer_path))

                return (self._session, self._tokenizer), None
            except (ImportError, FileNotFoundError, RuntimeError, OSError, AttributeError) as exc:
                if not self.fallback_to_heuristic:
                    if isinstance(exc, FileNotFoundError):
                        raise
                    raise FileNotFoundError(
                        f"Falha ao inicializar runtime ONNX/tokenizer: {exc}"
                    ) from exc
                return None, f"ONNX runtime initialization failed: {exc}"

    def _ensure_loaded(self) -> tuple[Any, Any] | None:
        """Carrega sessão ONNX e tokenizer de forma thread-safe sob RLock."""
        runtime, _ = self._resolve_runtime()
        return runtime

    def _encode_pair(
        self, tokenizer: Any, premise: str, hypothesis: str
    ) -> tuple[list[int], list[int], list[int]]:
        try:
            encoded = tokenizer.encode(premise, hypothesis)
        except TypeError:
            encoded = tokenizer.encode(f"{premise} [SEP] {hypothesis}")

        if isinstance(encoded, dict):
            ids = [int(x) for x in encoded.get("input_ids", [])]
            mask = [int(x) for x in encoded.get("attention_mask", [1] * len(ids))]
            type_ids = [int(x) for x in encoded.get("token_type_ids", [0] * len(ids))]
            return ids, mask, type_ids

        ids = [int(x) for x in getattr(encoded, "ids", [])]
        mask = [int(x) for x in getattr(encoded, "attention_mask", [1] * len(ids))]
        type_ids = [int(x) for x in getattr(encoded, "type_ids", [0] * len(ids))]
        return ids, mask, type_ids

    def _build_batch_feed_dict(
        self,
        session: Any,
        encoded_batch: list[tuple[list[int], list[int], list[int]]],
    ) -> dict[str, Any]:
        max_len = max((len(ids) for ids, _, _ in encoded_batch), default=1)
        max_len = max(1, max_len)
        padded_ids: list[list[int]] = []
        padded_masks: list[list[int]] = []
        padded_types: list[list[int]] = []
        padded_positions: list[list[int]] = []
        for ids, mask, type_ids in encoded_batch:
            pad_len = max_len - len(ids)
            padded_ids.append([*ids, *([0] * pad_len)])
            padded_masks.append([*mask, *([0] * pad_len)])
            padded_types.append([*type_ids, *([0] * pad_len)])
            padded_positions.append(list(range(max_len)))

        batch_size = len(encoded_batch)
        available_arrays: dict[str, list[list[int]]] = {
            "input_ids": padded_ids,
            "attention_mask": padded_masks,
            "token_type_ids": padded_types,
            "position_ids": padded_positions,
        }
        np_mod: Any = None
        try:
            import numpy as np  # type: ignore[import-not-found,unused-ignore]

            np_mod = np

            def _to_tensor(seq: list[list[int]]) -> Any:
                return np.asarray(seq, dtype=np.int64)
        except ImportError:

            def _to_tensor(seq: list[list[int]]) -> Any:
                return seq

        raw_inputs: list[Any] = []
        if hasattr(session, "get_inputs"):
            try:
                raw_inputs = [inp for inp in session.get_inputs() if hasattr(inp, "name")]
            except (AttributeError, RuntimeError, TypeError, ValueError):
                raw_inputs = []

        if not raw_inputs:
            return {
                "input_ids": _to_tensor(available_arrays["input_ids"]),
                "attention_mask": _to_tensor(available_arrays["attention_mask"]),
            }

        feed: dict[str, Any] = {}
        for inp in raw_inputs:
            name = str(inp.name)
            if name in available_arrays:
                feed[name] = _to_tensor(available_arrays[name])
            elif name.startswith("past_key_values."):
                shape = list(getattr(inp, "shape", []) or [])
                num_heads = int(shape[1]) if len(shape) >= 4 and isinstance(shape[1], int) else 2
                head_dim = int(shape[3]) if len(shape) >= 4 and isinstance(shape[3], int) else 64
                if np_mod is not None:
                    feed[name] = np_mod.zeros(
                        (batch_size, num_heads, 0, head_dim), dtype=np_mod.float32
                    )
                else:
                    feed[name] = [[[[0.0] * head_dim][:0]] * num_heads] * batch_size
            elif "mask" in name:
                feed[name] = _to_tensor(available_arrays["attention_mask"])
            elif "type" in name:
                feed[name] = _to_tensor(available_arrays["token_type_ids"])
            elif "pos" in name:
                feed[name] = _to_tensor(available_arrays["position_ids"])
            else:
                feed[name] = _to_tensor(available_arrays["input_ids"])
        return feed

    def _build_feed_dict(
        self,
        session: Any,
        input_ids: list[int],
        attention_mask: list[int],
        token_type_ids: list[int],
    ) -> dict[str, Any]:
        return self._build_batch_feed_dict(session, [(input_ids, attention_mask, token_type_ids)])

    def _load_id2label(self) -> dict[int, str]:
        """Thread-safely load id2label map from sibling config.json when present."""
        with self._lock:
            if self._id2label_loaded and self._id2label is not None:
                return self._id2label
            if not self._allow_disk_config:
                self._id2label = {}
                self._id2label_loaded = True
                return {}
            mapping: dict[int, str] = {}
            config_path = self.model_path.parent / "config.json"
            if config_path.exists():
                try:
                    raw = json.loads(config_path.read_text(encoding="utf-8"))
                    raw_map = raw.get("id2label")
                    if isinstance(raw_map, dict):
                        for k, v in raw_map.items():
                            try:
                                mapping[int(k)] = str(v).lower()
                            except (TypeError, ValueError):
                                continue
                except (OSError, ValueError, TypeError):
                    mapping = {}
            self._id2label = mapping
            self._id2label_loaded = True
            return mapping

    def _resolve_nli_indices(self, num_logits: int) -> tuple[int, int]:
        """Resolve (entailment_idx, contradiction_idx) using config.json id2label or NLI defaults."""
        id2label = self._load_id2label()
        if id2label:
            entail_idx: int | None = None
            contra_idx: int | None = None
            for idx, label in id2label.items():
                if 0 <= idx < num_logits:
                    if any(tok in label for tok in ("entail", "positive", "true", "label_1")):
                        entail_idx = idx
                    elif any(
                        tok in label for tok in ("contradict", "negative", "false", "label_0")
                    ):
                        contra_idx = idx
            if entail_idx is not None:
                if contra_idx is None:
                    contra_idx = 0 if entail_idx != 0 else max(0, num_logits - 1)
                return entail_idx, contra_idx
        return num_logits - 1, 0

    def _encode_candidate_token_id(self, tokenizer: Any, candidate: str) -> int | None:
        """Resolve a representative token ID for a CausalLM candidate label."""
        for variant in (candidate, f" {candidate}", candidate.lower()):
            try:
                encoded = tokenizer.encode(variant)
            except TypeError:
                encoded = tokenizer.encode(variant)
            ids = (
                [int(x) for x in encoded.get("input_ids", [])]
                if isinstance(encoded, dict)
                else [int(x) for x in getattr(encoded, "ids", [])]
            )
            if ids:
                return ids[0]
        return None

    def _is_causal_lm_output(self, logits: list[float]) -> bool:
        return len(logits) > 1000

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

    def _score_logits_vector(self, logits: list[float]) -> tuple[float, float]:
        if not logits:
            return 0.0, 0.5
        if self._is_causal_lm_output(logits):
            raise _CausalLMVocabError(
                f"ONNX model '{self.model_path}' outputs an uncalibrated CausalLM vocab head "
                f"(logits={len(logits)}), not an NLI classification head (<=16 logits)"
            )
        if len(logits) == 1:
            return logits[0], _sigmoid(logits[0])
        entail_idx, contra_idx = self._resolve_nli_indices(len(logits))
        probs = _softmax(logits)
        return logits[entail_idx] - logits[contra_idx], probs[entail_idx]

    def _score_pair(
        self,
        session: Any,
        tokenizer: Any,
        premise: str,
        hypothesis: str,
    ) -> tuple[float, float]:
        input_ids, attention_mask, token_type_ids = self._encode_pair(
            tokenizer, premise, hypothesis
        )
        feed = self._build_feed_dict(session, input_ids, attention_mask, token_type_ids)
        outputs = session.run(None, feed)
        logits = _unwrap_logits(outputs[0])
        return self._score_logits_vector(logits)

    def _score_pairs_batch(
        self,
        session: Any,
        tokenizer: Any,
        premise: str,
        hypotheses: list[str],
    ) -> list[tuple[float, float]]:
        if len(hypotheses) <= 1:
            return [self._score_pair(session, tokenizer, premise, h) for h in hypotheses]

        encoded_batch = [self._encode_pair(tokenizer, premise, h) for h in hypotheses]
        feed = self._build_batch_feed_dict(session, encoded_batch)
        try:
            outputs = session.run(None, feed)
            raw_rows = outputs[0].tolist() if hasattr(outputs[0], "tolist") else outputs[0]
            if isinstance(raw_rows, (list, tuple)):
                if len(raw_rows) == len(hypotheses):
                    return [self._score_logits_vector(_unwrap_logits(row)) for row in raw_rows]
                if len(raw_rows) == 1:
                    first = self._score_logits_vector(_unwrap_logits(raw_rows[0]))
                    rest = [
                        self._score_pair(session, tokenizer, premise, h) for h in hypotheses[1:]
                    ]
                    return [first, *rest]
        except _CausalLMVocabError:
            raise
        except (RuntimeError, ValueError, TypeError, AttributeError, IndexError) as exc:
            logger.debug("ONNX batch inference fell back to per-pair scoring: %s", exc)
        return [self._score_pair(session, tokenizer, premise, h) for h in hypotheses]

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
