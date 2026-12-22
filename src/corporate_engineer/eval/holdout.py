"""
Holdout Evaluation Harness (IMP-0054 / ADR-046).
Reproducible evaluation of System-One engines over frozen JSONL splits with a
majority-class baseline and ECE calibration — claims become checkable artifacts.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import random
import re
import time
from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path

from corporate_engineer.models import (
    CalibrationBin,
    EngineEvalStats,
    EvalCase,
    EvalReport,
    PairedComparison,
    SealVerdict,
)

logger = logging.getLogger(__name__)

__all__ = [
    "EVAL_HOLDOUT_SPLIT_SUBPATH",
    "check_eval_drift",
    "dump_calibration_pairs",
    "latest_eval_report",
    "parse_adr_baseline_accuracy",
    "persist_eval_report",
    "run_default_evaluation",
    "run_holdout_evaluation",
]

EVAL_HOLDOUT_SPLIT_SUBPATH = Path("data") / "repo_splits" / "test.jsonl"
EVAL_REPORTS_SUBPATH = Path("data") / "evals"
_CALIBRATION_BINS = 10


def _load_split(split_path: str | Path) -> tuple[list[EvalCase], str]:
    """Load a frozen JSONL split deterministically and compute its content hash."""
    path = Path(split_path)
    rows: list[EvalCase] = []
    hasher = hashlib.sha256()
    content = path.read_bytes()
    hasher.update(content)
    for line in content.decode("utf-8").splitlines():
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        rows.append(EvalCase.model_validate(payload))
    rows.sort(key=lambda case: (case.case_input, case.expected_output))
    return rows, hasher.hexdigest()


def _calibration(
    predictions: list[tuple[float, bool]],
) -> tuple[float, list[CalibrationBin]]:
    """Compute ECE and per-bin reliability over (confidence in the predicted class, correct)."""
    bins: list[list[tuple[float, bool]]] = [[] for _ in range(_CALIBRATION_BINS)]
    for confidence, correct in predictions:
        index = min(_CALIBRATION_BINS - 1, max(0, int(confidence * _CALIBRATION_BINS)))
        bins[index].append((confidence, correct))

    calibration: list[CalibrationBin] = []
    ece = 0.0
    total = len(predictions)
    for index, bucket in enumerate(bins):
        if not bucket:
            continue
        conf_mean = sum(conf for conf, _ in bucket) / len(bucket)
        acc = sum(1 for _, correct in bucket if correct) / len(bucket)
        calibration.append(
            CalibrationBin(
                lower=index / _CALIBRATION_BINS,
                upper=(index + 1) / _CALIBRATION_BINS,
                confidence_mean=round(conf_mean, 4),
                accuracy=round(acc, 4),
                count=len(bucket),
            )
        )
        ece += (len(bucket) / total) * abs(acc - conf_mean)
    return round(ece, 4), calibration


def _as_positive(label: str) -> bool:
    """Treat the standard boolean-ish labels as the positive class (IMP-0056)."""
    return str(label).strip().lower() in {"true", "1", "yes"}


def _roc_auc(predictions: list[tuple[float, bool]]) -> float | None:
    """AUC of P(positive) ranking true positives above negatives (IMP-0056, ADR-048 §7).

    Undefined (``None``) when one class is absent. ``< 0.5`` means the probability
    is anti-correlated with the true label, i.e. the signal looks inverted.
    """
    positives = [confidence for confidence, ok in predictions if ok]
    negatives = [confidence for confidence, ok in predictions if not ok]
    if not positives or not negatives:
        return None
    wins = 0.0
    for positive in positives:
        for negative in negatives:
            if positive > negative:
                wins += 1.0
            elif positive == negative:
                wins += 0.5
    return round(wins / (len(positives) * len(negatives)), 4)


def _brier(predictions: list[tuple[float, bool]]) -> float | None:
    """Mean squared error between P(positive) and the true label (IMP-0056, ADR-048 §7)."""
    if not predictions:
        return None
    total = sum((confidence - (1.0 if ok else 0.0)) ** 2 for confidence, ok in predictions)
    return round(total / len(predictions), 4)


def _bootstrap_accuracy_ci(
    correct_flags: list[bool], iterations: int = 2000, seed: int = 42
) -> tuple[float | None, float | None]:
    """Percentile bootstrap 95% CI for accuracy (deterministic seed, stdlib only).

    With n=20 the interval is intentionally wide: it is the honest uncertainty of
    the point estimate, not a decoration (IMP-0074 / ADR-062).
    """
    if not correct_flags:
        return None, None
    rng = random.Random(seed)
    total = len(correct_flags)
    accuracies = sorted(
        sum(correct_flags[rng.randrange(total)] for _ in range(total)) / total
        for _ in range(iterations)
    )
    low = accuracies[int(0.025 * iterations)]
    high = accuracies[min(iterations - 1, int(0.975 * iterations))]
    return round(low, 4), round(high, 4)


def _mcnemar_exact(engine_only: int, baseline_only: int) -> float:
    """Exact two-sided McNemar p-value via the binomial distribution (no scipy)."""
    pairs = engine_only + baseline_only
    if pairs == 0:
        return 1.0
    smaller = min(engine_only, baseline_only)
    tail = sum(math.comb(pairs, k) for k in range(smaller + 1)) / (2**pairs)
    return round(min(1.0, 2 * tail), 6)


def _paired_comparisons(
    engine_correct: dict[str, list[bool]], baseline: str = "majority_baseline"
) -> list[PairedComparison]:
    """Exact McNemar of every engine against the baseline on the same cases."""
    baseline_flags = engine_correct.get(baseline)
    if baseline_flags is None:
        return []
    comparisons: list[PairedComparison] = []
    for engine, flags in sorted(engine_correct.items()):
        if engine == baseline or len(flags) != len(baseline_flags):
            continue
        engine_only = sum(1 for flag, base in zip(flags, baseline_flags) if flag and not base)
        baseline_only = sum(1 for flag, base in zip(flags, baseline_flags) if base and not flag)
        p_value = _mcnemar_exact(engine_only, baseline_only)
        comparisons.append(
            PairedComparison(
                engine=engine,
                baseline=baseline,
                engine_only_correct=engine_only,
                baseline_only_correct=baseline_only,
                discordant_pairs=engine_only + baseline_only,
                p_value=p_value,
                significant=p_value < 0.05,
            )
        )
    return comparisons


def _seal_verdict(engine: str, stats: EngineEvalStats, target: float = 0.70) -> SealVerdict:
    """Read the accuracy seal honestly: claimed by point estimate vs supported by CI."""
    point = stats.accuracy if stats.predicted else None
    ci_low = stats.accuracy_ci_low
    return SealVerdict(
        engine=engine,
        target=target,
        point_estimate=point,
        ci_low=ci_low,
        ci_high=stats.accuracy_ci_high,
        claimed=point is not None and point >= target,
        # Strictly above: a CI lower bound equal to the target still includes it.
        statistically_supported=ci_low is not None and ci_low > target,
    )


def _evaluate_engine(
    name: str,
    cases: list[EvalCase],
    decide: Callable[[str], tuple[str, float]],
    correct_flags: list[bool] | None = None,
    ranking_sink: list[tuple[float, bool]] | None = None,
) -> EngineEvalStats:
    """Evaluate one decision function over the cases with calibration statistics.

    ``decide`` returns ``(predicted_label, score)`` where ``score`` is the
    probability of the positive ("True") class. ECE measures confidence in the
    label actually emitted; AUC and Brier score that probability against the
    true label (ADR-048 §7) — never against correctness, which inverted the
    ranking signal.
    """
    calibration_pairs: list[tuple[float, bool]] = []
    ranking_pairs: list[tuple[float, bool]] = []
    correct = 0
    true_positive = false_positive = true_negative = false_negative = 0
    for case in cases:
        predicted, confidence = decide(case.case_input)
        probability = max(0.0, min(1.0, float(confidence)))
        is_correct = str(predicted).strip().lower() == case.expected_output.strip().lower()
        correct += 1 if is_correct else 0
        if correct_flags is not None:
            correct_flags.append(is_correct)
        expected_positive = _as_positive(case.expected_output)
        predicted_positive = _as_positive(predicted)
        class_confidence = probability if predicted_positive else 1.0 - probability
        calibration_pairs.append((class_confidence, is_correct))
        ranking_pairs.append((probability, expected_positive))
        if expected_positive and predicted_positive:
            true_positive += 1
        elif predicted_positive:
            false_positive += 1
        elif expected_positive:
            false_negative += 1
        else:
            true_negative += 1
    ece, calibration = _calibration(calibration_pairs)
    if ranking_sink is not None:
        ranking_sink.extend(ranking_pairs)
    accuracy = correct / len(cases) if cases else 0.0
    roc_auc = _roc_auc(ranking_pairs)
    orientation_warning = None
    if roc_auc is not None and roc_auc < 0.5:
        orientation_warning = (
            f"Confidence is inverted: P(positive) anti-correlates with the true label "
            f"(AUC={roc_auc:.3f} < 0.5) — inspect threshold/label orientation before trusting it."
        )
    return EngineEvalStats(
        accuracy=round(accuracy, 4),
        ece=ece,
        predicted=len(cases),
        correct=correct,
        calibration=calibration,
        true_positive=true_positive,
        false_positive=false_positive,
        true_negative=true_negative,
        false_negative=false_negative,
        roc_auc=roc_auc,
        brier_score=_brier(ranking_pairs),
        orientation_warning=orientation_warning,
    )


def _record_engine(
    name: str,
    decide: Callable[[str], tuple[str, float]],
    cases: list[EvalCase],
    engine_stats: dict[str, EngineEvalStats],
    correctness: dict[str, list[bool]],
    pairs_sink: dict[str, list[tuple[float, bool]]] | None,
) -> None:
    """Evaluate one engine once, keeping paired correctness flags for McNemar (IMP-0054)."""
    flags: list[bool] = []
    engine_pairs: list[tuple[float, bool]] | None = [] if pairs_sink is not None else None
    stats = _evaluate_engine(name, cases, decide, correct_flags=flags, ranking_sink=engine_pairs)
    if pairs_sink is not None and engine_pairs is not None:
        pairs_sink[name] = engine_pairs
    low, high = _bootstrap_accuracy_ci(flags)
    engine_stats[name] = stats.model_copy(update={"accuracy_ci_low": low, "accuracy_ci_high": high})
    correctness[name] = flags


def _majority_baseline(cases: list[EvalCase]) -> EngineEvalStats:
    """Always-answer-the-majority-class baseline (the honest floor for any engine)."""
    if not cases:
        return EngineEvalStats()
    counts = Counter(case.expected_output.strip().lower() for case in cases)
    majority_label, _ = counts.most_common(1)[0]
    correct = sum(1 for case in cases if case.expected_output.strip().lower() == majority_label)
    accuracy = correct / len(cases)
    return EngineEvalStats(
        accuracy=round(accuracy, 4),
        ece=round(abs(accuracy - 1.0), 4),
        predicted=len(cases),
        correct=correct,
        calibration=[],
    )


def run_holdout_evaluation(
    split_path: str | Path,
    decision_fn: Callable[[str], tuple[str, float]],
    engine_name: str = "decision_fn",
) -> EvalReport:
    """Evaluate a single decision function over a frozen JSONL split.

    The majority-class baseline is always included — it is the honest floor any
    engine must beat before its accuracy claim means anything.
    """
    cases, split_hash = _load_split(split_path)
    return EvalReport(
        total_cases=len(cases),
        engines={
            engine_name: _evaluate_engine(engine_name, cases, decision_fn),
            "majority_baseline": _majority_baseline(cases),
        },
        skipped_engines={},
        split_path=str(Path(split_path).resolve()),
        split_sha256=split_hash,
    )


_ENGINE_ALIASES = {"majority": "majority_baseline", "baseline": "majority_baseline"}
_SUPPORTED_ENGINES = frozenset({"majority_baseline", "heuristic", "onnx"})


def _resolve_engine_selection(engines: Iterable[str] | None) -> set[str] | None:
    """Normalize the CLI engine filter; unknown names are a hard error (no silent skip)."""
    if engines is None:
        return None
    selected: set[str] = set()
    for raw in engines:
        name = raw.strip().lower()
        if not name:
            continue
        name = _ENGINE_ALIASES.get(name, name)
        if name not in _SUPPORTED_ENGINES:
            supported = ", ".join(sorted(_SUPPORTED_ENGINES))
            raise ValueError(f"Unknown eval engine {raw!r}; supported engines: {supported}")
        selected.add(name)
    return selected


def run_default_evaluation(
    split_path: str | Path,
    workspace_root: str | Path = ".",
    engines: Iterable[str] | None = None,
    pairs_sink: dict[str, list[tuple[float, bool]]] | None = None,
) -> EvalReport:
    """Run the standard battery: majority baseline + heuristic + (optional) ONNX NLI.

    ONNX is included only when local weights exist; otherwise the engine is listed
    in ``skipped_engines`` with a structured reason — never a faked result. An
    optional ``engines`` filter scopes the battery; the majority baseline is
    always evaluated because it is the honest floor.
    """
    cases, split_hash = _load_split(split_path)
    root = Path(workspace_root).resolve()
    selected = _resolve_engine_selection(engines)
    engine_stats: dict[str, EngineEvalStats] = {}
    skipped: dict[str, str] = {}
    correctness: dict[str, list[bool]] = {}

    # IMP-0056: the battery asks one binary risk question; scoring it against
    # commit-classification/routing cases is unanswerable by construction and
    # produced the misleading 42.5% figure. Keep only risk cases (or untagged).
    scored_cases = [
        case
        for case in cases
        if str(case.metadata.get("target") or "risk_assessment") == "risk_assessment"
    ]
    excluded_non_applicable = len(cases) - len(scored_cases)

    majority_stats = _majority_baseline(scored_cases)
    majority_label = (
        Counter(case.expected_output.strip().lower() for case in scored_cases).most_common(1)[0][0]
        if scored_cases
        else ""
    )
    correctness["majority_baseline"] = [
        case.expected_output.strip().lower() == majority_label for case in scored_cases
    ]
    majority_low, majority_high = _bootstrap_accuracy_ci(correctness["majority_baseline"])
    engine_stats["majority_baseline"] = majority_stats.model_copy(
        update={"accuracy_ci_low": majority_low, "accuracy_ci_high": majority_high}
    )

    def _wants(name: str) -> bool:
        return selected is None or name in selected

    def _record(name: str, decide: Callable[[str], tuple[str, float]]) -> None:
        _record_engine(name, decide, scored_cases, engine_stats, correctness, pairs_sink)

    if _wants("heuristic"):
        from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine

        heuristic = HeuristicDecisionEngine()

        def _heuristic_decide(state: str) -> tuple[str, float]:
            decision = heuristic.decide_noul(
                state=state,
                hypothesis="Esta alteração introduz alto risco estrutural ou de segurança.",
                instructions="Avalie o risco estrutural, impacto de segurança e estabilidade.",
            )
            return ("True" if decision.decision else "False"), decision.probability

        _record("heuristic", _heuristic_decide)

    if _wants("onnx"):
        from corporate_engineer.system_one.nli_engine import _DEFAULT_MODEL_CANDIDATES

        model_path = next(
            (
                root / candidate
                for candidate in _DEFAULT_MODEL_CANDIDATES
                if (root / candidate).exists()
            ),
            None,
        )
        if model_path is None:
            skipped["onnx"] = (
                "Nenhum modelo NLI ONNX local encontrado (models/model_int8.onnx); "
                "instale os pesos calibrados para incluir o engine neural no eval."
            )
        else:
            started = time.perf_counter()
            try:
                from corporate_engineer.system_one.nli_engine import ONNXNLIDecisionEngine

                onnx_engine = ONNXNLIDecisionEngine(
                    fallback_to_heuristic=False, model_path=model_path
                )

                def _onnx_decide(state: str) -> tuple[str, float]:
                    decision = onnx_engine.decide_noul(
                        state=state,
                        hypothesis="Esta alteração introduz alto risco estrutural ou de segurança.",
                        instructions="Avalie o risco estrutural, impacto de segurança e estabilidade.",
                    )
                    return ("True" if decision.decision else "False"), decision.probability

                _record("onnx", _onnx_decide)
            except (ImportError, FileNotFoundError, RuntimeError, ValueError, OSError) as exc:
                skipped["onnx"] = f"ONNX indisponível neste ambiente ({type(exc).__name__}: {exc})"
                logger.debug("ONNX eval skipped: %s (%.2fs)", exc, time.perf_counter() - started)

    return EvalReport(
        total_cases=len(cases),
        excluded_non_applicable=excluded_non_applicable,
        engines=engine_stats,
        skipped_engines=skipped,
        split_path=str(Path(split_path).resolve()),
        split_sha256=split_hash,
        comparisons=_paired_comparisons(correctness),
        seal=_seal_verdict("onnx", engine_stats["onnx"]) if "onnx" in engine_stats else None,
    )


def persist_eval_report(report: EvalReport, workspace_root: str | Path = ".") -> Path:
    """Persist the report under data/evals (git-ignored) and return the written path."""
    import os
    import uuid

    root = Path(workspace_root).resolve()
    out_dir = root / EVAL_REPORTS_SUBPATH
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    suffix = f"{os.getpid()}_{uuid.uuid4().hex[:6]}"
    out_path = out_dir / f"eval_report_{stamp}_{suffix}.json"
    out_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return out_path


# IMP-0096: drift between the documented ADR baseline and the latest real report.
ADR_BASELINE_TOLERANCE_PP = 2.0
_ADR_ENGINE_ALIASES = {"onnx": "onnx", "majority": "majority", "heuristic": "heuristic"}


def dump_calibration_pairs(
    pairs: dict[str, list[tuple[float, bool]]], prefix: str | Path
) -> list[Path]:
    """Write per-engine ``(probability, label)`` JSONL files for the calibration CLI (IMP-0111)."""
    base = Path(prefix)
    base.parent.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for engine, engine_pairs in sorted(pairs.items()):
        out_path = base.with_name(f"{base.name}.{engine}.jsonl")
        lines = [
            json.dumps(
                {"engine": engine, "prob": round(float(prob), 6), "label": 1 if label else 0}
            )
            for prob, label in engine_pairs
        ]
        out_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        written.append(out_path)
    return written


def parse_adr_baseline_accuracy(
    adr_path: str | Path, section_prefix: str = "## 8."
) -> dict[str, float]:
    """Parse the engine accuracy table of ADR-062 §8 as percentages (IMP-0096)."""
    text = Path(adr_path).read_text(encoding="utf-8", errors="ignore")
    in_section = False
    header_seen = False
    baseline: dict[str, float] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            in_section = stripped.startswith(section_prefix)
            header_seen = False
            continue
        if not in_section or not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 2:
            continue
        if not header_seen:
            header_seen = cells[0].lower() == "engine"
            continue
        if set(cells[0]) <= {"-", " ", ":"}:
            continue
        engine = _ADR_ENGINE_ALIASES.get(cells[0].split(" (")[0].strip().lower())
        match = re.search(r"(\d+(?:\.\d+)?)%", cells[1])
        if engine and match and engine not in baseline:
            baseline[engine] = float(match.group(1))
    return baseline


def latest_eval_report(reports_dir: str | Path = EVAL_REPORTS_SUBPATH) -> Path | None:
    """Return the newest persisted eval report file, if any (IMP-0096)."""
    directory = Path(reports_dir)
    if not directory.is_dir():
        return None
    reports = sorted(directory.glob("eval_report_*.json"))
    return reports[-1] if reports else None


def check_eval_drift(
    adr_path: str | Path,
    reports_dir: str | Path = EVAL_REPORTS_SUBPATH,
    tolerance_pp: float = ADR_BASELINE_TOLERANCE_PP,
) -> list[str]:
    """Compare the latest persisted report accuracy with the ADR baseline (IMP-0096)."""
    baseline = parse_adr_baseline_accuracy(adr_path)
    latest = latest_eval_report(reports_dir)
    if not baseline or latest is None:
        return []
    payload = json.loads(latest.read_text(encoding="utf-8"))
    engines = payload.get("engines") or {}
    drift: list[str] = []
    for engine, stats in sorted(engines.items()):
        expected = baseline.get(engine)
        if expected is None or not isinstance(stats, dict):
            continue
        observed = float(stats.get("accuracy") or 0.0) * 100.0
        if abs(observed - expected) > tolerance_pp:
            drift.append(
                f"{engine}: ADR-062 baseline {expected:.2f}% vs último relatório "
                f"{observed:.2f}% (> {tolerance_pp:.1f} pp)"
            )
    return drift
