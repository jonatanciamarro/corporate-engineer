"""
Shift-Left TDD & Chaos Matrix Tests for IMP-0049 / ADR-042:
- Dual SystemOneTrainer (NLI SequenceClassification + CausalLM)
- ONNXNLIDecisionEngine id2label mapping & optional CausalLM target-token scoring
- RepoDatasetExtractor with CanonicalSecretScanner, grouped anti-leakage splits & git resilience
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from corporate_engineer.models import RepoExtractionReport
from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner
from corporate_engineer.system_one import (
    ONNXNLIDecisionEngine,
    RepoDatasetExtractor,
    SystemOneTrainer,
)
from corporate_engineer.telemetry.fallback import capture_fallback_events


class _DummyTokenEncoding:
    def __init__(self, ids: list[int]) -> None:
        self.ids = ids
        self.attention_mask = [1] * len(ids)
        self.type_ids = [0] * len(ids)


class _DummyTokenizer:
    def __init__(self, vocab: dict[str, int] | None = None) -> None:
        self.vocab = vocab or {"True": 10, "False": 11, "feat": 20, "fix": 21, "docs": 22}

    def encode(self, text: str, text_pair: str | None = None) -> _DummyTokenEncoding:
        combined = f"{text} {text_pair}" if text_pair else text
        for key, tok_id in self.vocab.items():
            if combined.strip() == key:
                return _DummyTokenEncoding([tok_id])
        return _DummyTokenEncoding([1, 2, 3])


class _DummyInputMeta:
    def __init__(self, name: str, shape: list[Any] | None = None) -> None:
        self.name = name
        self.shape = shape or [1, 3]


class _FakeNLISession:
    """Simulates a 3-class SequenceClassification NLI ONNX model."""

    def __init__(self, entailment_idx: int = 0, contradiction_idx: int = 2) -> None:
        self.entailment_idx = entailment_idx
        self.contradiction_idx = contradiction_idx

    def get_inputs(self) -> list[_DummyInputMeta]:
        return [_DummyInputMeta("input_ids"), _DummyInputMeta("attention_mask")]

    def run(self, _output_names: Any, feed: dict[str, Any]) -> list[list[list[float]]]:
        del _output_names, feed
        logits = [0.0, 0.0, 0.0]
        logits[self.entailment_idx] = 4.0
        logits[self.contradiction_idx] = -2.0
        return [[logits]]


class _FakeCausalLMSession:
    """Simulates a 2000-vocab CausalLM ONNX model with calibrated target token logits."""

    def __init__(self, target_logits: dict[int, float]) -> None:
        self.target_logits = target_logits

    def get_inputs(self) -> list[_DummyInputMeta]:
        return [
            _DummyInputMeta("input_ids"),
            _DummyInputMeta("attention_mask"),
            _DummyInputMeta("position_ids"),
            _DummyInputMeta("past_key_values.0.key", [1, 2, 0, 64]),
        ]

    def run(self, _output_names: Any, feed: dict[str, Any]) -> list[list[list[list[float]]]]:
        del _output_names, feed
        vocab_logits = [-5.0] * 2000
        for tok_id, val in self.target_logits.items():
            vocab_logits[tok_id] = val
        return [[[vocab_logits]]]


# ---------------------------------------------------------------------------
# CHAOS-004: NLI id2label + Optional CausalLM Target-Token Scoring
# ---------------------------------------------------------------------------


def test_nli_engine_id2label_and_optional_causal_lm_scoring(tmp_path: Path) -> None:
    """CHAOS-004: Respect config.json id2label for NLI and guard vs score CausalLM tokens."""
    model_dir = tmp_path / "nli_model"
    model_dir.mkdir(parents=True)
    onnx_file = model_dir / "model_int8.onnx"
    onnx_file.write_bytes(b"fake-onnx")
    (model_dir / "config.json").write_text(
        json.dumps({"id2label": {"0": "ENTAILMENT", "1": "NEUTRAL", "2": "CONTRADICTION"}}),
        encoding="utf-8",
    )

    nli_engine = ONNXNLIDecisionEngine(
        model_path=onnx_file,
        fallback_to_heuristic=False,
        session=_FakeNLISession(entailment_idx=0, contradiction_idx=2),
        tokenizer=_DummyTokenizer(),
    )
    noul = nli_engine.decide_noul(
        state="Alteração crítica de autenticação",
        hypothesis="Esta mudança é de alto risco",
    )
    assert noul.engine_name == "onnx-nli"
    assert noul.decision is True
    assert noul.probability > 0.9

    # CausalLM with allow_causal_lm_scoring=False MUST still emit FallbackEvent (ADR-041)
    causal_dir = tmp_path / "causal_model"
    causal_dir.mkdir(parents=True)
    causal_onnx = causal_dir / "model.onnx"
    causal_onnx.write_bytes(b"fake-causal")
    causal_session = _FakeCausalLMSession(
        target_logits={10: 6.0, 11: -1.0, 20: 5.0, 21: 0.5, 22: -2.0}
    )
    tokenizer = _DummyTokenizer()

    guarded_engine = ONNXNLIDecisionEngine(
        model_path=causal_onnx,
        fallback_to_heuristic=True,
        session=causal_session,
        tokenizer=tokenizer,
    )
    with capture_fallback_events() as events:
        guarded_dec = guarded_engine.decide_noul(state="diff", hypothesis="Risco alto")
    assert guarded_dec.engine_name == "heuristic-fallback"
    assert any("CausalLM" in e.reason for e in events)

    # CausalLM with allow_causal_lm_scoring=True MUST score target token logits cleanly
    causal_engine = ONNXNLIDecisionEngine(
        model_path=causal_onnx,
        fallback_to_heuristic=False,
        session=causal_session,
        tokenizer=tokenizer,
        allow_causal_lm_scoring=True,
    )
    causal_noul = causal_engine.decide_noul(state="diff de auth", hypothesis="Risco alto")
    assert causal_noul.engine_name == "onnx-causal-lm"
    assert causal_noul.decision is True
    assert causal_noul.probability > 0.95

    causal_choice = causal_engine.decide_choice(
        state="Adiciona endpoint novo",
        choices=["feat", "fix", "docs"],
    )
    assert causal_choice.engine_name == "onnx-causal-lm"
    assert causal_choice.choice == "feat"
    assert causal_choice.confidence > 0.9


# ---------------------------------------------------------------------------
# Dual SystemOneTrainer (NLI SequenceClassification + CausalLM)
# ---------------------------------------------------------------------------


def test_trainer_supports_nli_default_and_causal_lm_mode(tmp_path: Path) -> None:
    """SystemOneTrainer defaults to compact NLI Cross-Encoder and supports causal_lm."""
    nli_trainer = SystemOneTrainer()
    assert nli_trainer.training_mode == "nli"
    nli_recipe = nli_trainer.generate_colab_recipe(
        dataset_path="data/repo_splits/train_nli_pairs.jsonl"
    )
    assert "AutoModelForSequenceClassification" in nli_recipe
    assert "ORTModelForSequenceClassification" in nli_recipe
    assert "model_int8.onnx" in nli_recipe

    nli_nb = nli_trainer.generate_notebook(output_path=tmp_path / "nli_colab.ipynb")
    nb_data = json.loads(nli_nb.read_text(encoding="utf-8"))
    assert "ORTModelForSequenceClassification" in "".join(
        "".join(c.get("source", [])) for c in nb_data["cells"]
    )

    causal_trainer = SystemOneTrainer(model_id="Qwen/Qwen2.5-0.5B-Instruct")
    assert causal_trainer.training_mode == "causal_lm"
    assert "ORTModelForCausalLM" in causal_trainer.generate_colab_recipe()


# ---------------------------------------------------------------------------
# CHAOS-001, CHAOS-002, CHAOS-003: RepoDatasetExtractor
# ---------------------------------------------------------------------------


def _seed_workspace(root: Path) -> None:
    adr_dir = root / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    (adr_dir / "ADR-040-onnx-default.md").write_text(
        "# ADR-040: ONNX Default & Fallback Telemetry\n\n"
        "## 1. Contexto & Problema\nFallback silencioso no roteamento ONNX.\n\n"
        "## 3. Decisão Arquitetural\nEmitir FallbackEvent via stderr.\n",
        encoding="utf-8",
    )
    orch_dir = root / ".agents" / "orchestration"
    orch_dir.mkdir(parents=True)
    (orch_dir / "improvement-backlog.md").write_text(
        "# Backlog\n\n"
        "### 🔹 IMP-0047: ONNX Runtime Padrão no Sistema 1\n"
        "- **Categoria**: `RELIABILITY` | `ARCHITECTURE`\n"
        "- **Problema**: Fallback silencioso sem telemetria.\n"
        "- **Solução**: Adicionar telemetry/fallback.py e ONNX default.\n"
        "- **Componentes**: `system_one/nli_engine.py`, `telemetry/fallback.py`\n",
        encoding="utf-8",
    )


def test_repo_extractor_drops_secret_bearing_commits(tmp_path: Path) -> None:
    """CHAOS-002: Any commit/diff containing a secret must be dropped before writing JSONL."""
    _seed_workspace(tmp_path)
    fake_secret = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
    git_stdout = (
        "@@@COMMIT@@@aaaa11112222|feat(mcp): add client auth\n"
        "10\t2\tsrc/corporate_engineer/mcp/client.py\n"
        f"@@@COMMIT@@@bbbb33334444|fix(leak): remove {fake_secret} token\n"
        "1\t1\tsrc/corporate_engineer/config.py\n"
        "@@@COMMIT@@@cccc55556666|docs(readme): update install steps\n"
        "5\t0\tREADME.md\n"
    )

    def _fake_git(*_args: Any, **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args=["git"], returncode=0, stdout=git_stdout, stderr="")

    extractor = RepoDatasetExtractor(workspace_root=tmp_path, git_runner=_fake_git)
    out_dir = tmp_path / "data" / "repo_splits"
    report = extractor.export_repo_dataset(output_dir=out_dir)

    assert isinstance(report, RepoExtractionReport)
    assert report.source_stats.secrets_redacted_or_dropped >= 1
    for jsonl_path in out_dir.glob("*.jsonl"):
        content = jsonl_path.read_text(encoding="utf-8")
        assert fake_secret not in content


def test_repo_extractor_grouped_split_prevents_leakage(tmp_path: Path) -> None:
    """CHAOS-003: Samples from the same source_group must never span train/val/test."""
    _seed_workspace(tmp_path)
    commits = []
    for idx in range(15):
        kind = ("feat", "fix", "refactor", "test", "docs", "chore")[idx % 6]
        target = "src/corporate_engineer/mcp/client.py" if idx % 2 == 0 else "docs/guide.md"
        commits.append(
            f"@@@COMMIT@@@hash{idx:08d}|{kind}(core): change number {idx}\n3\t1\t{target}\n"
        )
    git_stdout = "".join(commits)

    def _fake_git(*_args: Any, **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args=["git"], returncode=0, stdout=git_stdout, stderr="")

    extractor = RepoDatasetExtractor(workspace_root=tmp_path, git_runner=_fake_git)
    out_dir = tmp_path / "data" / "repo_splits"
    report = extractor.export_repo_dataset(output_dir=out_dir)

    assert report.total_samples > 0
    assert Path(report.export_paths["train"]).exists()
    assert Path(report.export_paths["nli_pairs"]).exists()

    groups_by_split: dict[str, set[str]] = {}
    for split_name in ("train", "val", "test"):
        split_file = Path(report.export_paths[split_name])
        groups: set[str] = set()
        for line in split_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                groups.add(str(row["metadata"]["source_group"]))
        groups_by_split[split_name] = groups

    assert groups_by_split["train"].isdisjoint(groups_by_split["val"])
    assert groups_by_split["train"].isdisjoint(groups_by_split["test"])
    assert groups_by_split["val"].isdisjoint(groups_by_split["test"])


def test_repo_extractor_handles_git_timeout_and_dubious_ownership(tmp_path: Path) -> None:
    """CHAOS-001: Subprocess timeout or dubious ownership degrades gracefully with warnings."""
    _seed_workspace(tmp_path)

    def _timeout_git(*_args: Any, **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(cmd=["git", "log"], timeout=15.0)

    extractor = RepoDatasetExtractor(workspace_root=tmp_path, git_runner=_timeout_git)
    report = extractor.export_repo_dataset(output_dir=tmp_path / "data" / "splits")
    assert report.total_samples > 0  # Still extracted ADRs and backlog
    assert any("timeout" in w.lower() for w in report.warnings)

    def _dubious_git(*_args: Any, **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=["git"],
            returncode=128,
            stdout="",
            stderr="fatal: detected dubious ownership in repository",
        )

    extractor_dubious = RepoDatasetExtractor(workspace_root=tmp_path, git_runner=_dubious_git)
    report_dubious = extractor_dubious.export_repo_dataset(output_dir=tmp_path / "data" / "splits2")
    assert any("dubious ownership" in w.lower() for w in report_dubious.warnings)


def test_repo_extractor_path_confinement_rejects_traversal(tmp_path: Path) -> None:
    """Path traversal outside workspace_root must raise ValueError."""
    _seed_workspace(tmp_path)
    extractor = RepoDatasetExtractor(workspace_root=tmp_path)
    with pytest.raises(ValueError, match="workspace"):
        extractor.export_repo_dataset(output_dir=tmp_path.parent / "outside_escape")


def test_refiner_and_cli_auto_wiring_for_repo_extractor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify PromptRefiner maps new System-One extraction/training keywords and CLI works."""
    from corporate_engineer.cli.main import main as cli_main

    refiner = ContextAwarePromptRefiner()
    spec = refiner.refine("Executar extract-repo para dataset NLI e training-mode dual")
    assert spec.target_domain == "system_one"
    assert "src/corporate_engineer/system_one/repo_extractor.py" in spec.affected_modules

    _seed_workspace(tmp_path)
    monkeypatch.chdir(tmp_path)
    rc = cli_main(["dataset", "extract-repo", "--output", "data/repo_splits", "--format", "json"])
    assert rc == 0
    assert (tmp_path / "data" / "repo_splits" / "train_nli_pairs.jsonl").exists()

    rc_recipe = cli_main(
        [
            "dataset",
            "recipe",
            "--training-mode",
            "nli",
        ]
    )
    assert rc_recipe == 0
    assert (tmp_path / "scripts" / "train_system_one_nli_colab.py").exists()
    assert "ORTModelForSequenceClassification" in (
        tmp_path / "scripts" / "train_system_one_nli_colab.py"
    ).read_text(encoding="utf-8")

    rc_decide = cli_main(
        ["decide", "Escreva testes pytest", "--allow-causal-lm", "--format", "json"]
    )
    assert rc_decide == 0


def test_nli_engine_batches_choice_and_score_into_single_session_call(tmp_path: Path) -> None:
    """Batch NLI inference must evaluate all choice/score hypotheses in one session.run() call."""

    class _BatchTrackingNLISession:
        def __init__(self) -> None:
            self.call_count = 0
            self.last_batch_size = 0

        def get_inputs(self) -> list[_DummyInputMeta]:
            return [_DummyInputMeta("input_ids"), _DummyInputMeta("attention_mask")]

        def run(self, _output_names: Any, feed: dict[str, Any]) -> list[list[list[float]]]:
            del _output_names
            self.call_count += 1
            batch = feed["input_ids"]
            self.last_batch_size = len(batch)
            # Row 1 has highest entailment logit (index 1)
            rows = [[-1.0, 0.2 + idx * 1.5, 0.0] for idx in range(self.last_batch_size)]
            return [rows]

    model_dir = tmp_path / "batch_nli"
    model_dir.mkdir(parents=True)
    onnx_file = model_dir / "model_int8.onnx"
    onnx_file.write_bytes(b"fake-onnx")
    (model_dir / "config.json").write_text(
        json.dumps({"id2label": {"0": "contradiction", "1": "entailment", "2": "neutral"}}),
        encoding="utf-8",
    )

    session = _BatchTrackingNLISession()
    engine = ONNXNLIDecisionEngine(
        model_path=onnx_file,
        fallback_to_heuristic=False,
        session=session,
        tokenizer=_DummyTokenizer(),
    )
    dec = engine.decide_choice("Prompt", ["opt_a", "opt_b", "opt_c", "opt_d"])
    assert session.call_count == 1
    assert session.last_batch_size == 4
    assert dec.choice == "opt_d"
    assert dec.engine_name == "onnx-nli"

    score_dec = engine.decide_score("Prompt", ["low", "medium", "high"])
    assert session.call_count == 2
    assert session.last_batch_size == 3
    assert score_dec.level == "high"


def test_repo_extractor_nli_pairs_align_with_router_hypotheses() -> None:
    """NLI pairs must match SystemOneRouter hypotheses and include multiple hard negatives."""
    from corporate_engineer.models import TrainingSample
    from corporate_engineer.system_one.router import SystemOneRouter

    samples = [
        TrainingSample(
            instruction="Selecione o subagente especialista.",
            input="Escreva testes unitários pytest",
            output="tdd-guide",
            task_type="classification",
            metadata={"target": "agent_routing"},
        ),
        TrainingSample(
            instruction="Avalie risco.",
            input="Commit em mcp/client.py",
            output="True",
            task_type="noul",
            metadata={"target": "risk_assessment"},
        ),
    ]
    pairs = RepoDatasetExtractor.to_nli_pairs(samples)
    agent_pairs = [p for p in pairs if p["target"] == "agent_routing"]
    pos_agent = [p for p in agent_pairs if p["label"] == 1]
    neg_agent = [p for p in agent_pairs if p["label"] == 0]
    assert len(pos_agent) == 1
    assert len(neg_agent) >= 2
    assert (
        pos_agent[0]["hypothesis"] == f"tdd-guide: {SystemOneRouter.CANONICAL_AGENTS['tdd-guide']}"
    )

    risk_pairs = [p for p in pairs if p["target"] == "risk_assessment"]
    assert len(risk_pairs) == 1
    assert (
        risk_pairs[0]["hypothesis"]
        == "Esta modificação toca o núcleo da arquitetura, dados confidenciais ou introduz alto risco de regressão."
    )


def test_nli_colab_recipe_includes_torch_onnx_fallback_and_transformers_compat() -> None:
    """NLI Colab recipe must handle transformers 4/5 Trainer args and torch.onnx fallback."""
    recipe = SystemOneTrainer(training_mode="nli").generate_colab_recipe()
    assert "processing_class" in recipe
    assert "torch.onnx.export" in recipe
    assert "quantize_dynamic" in recipe
    assert "num_train_epochs=5" in recipe
