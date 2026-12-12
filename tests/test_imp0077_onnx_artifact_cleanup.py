"""Regression tests for IMP-0077: only calibrated NLI ONNX artifacts are candidates.

The legacy ``models/model.onnx`` (Qwen2 CausalLM) and ``models/qwen_int8_onnx/``
exports are not NLI heads: the runtime guard rejects them by construction. They
must never be auto-discovered as default System-One models.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from corporate_engineer.system_one.nli_runtime import (
    _DEFAULT_MODEL_CANDIDATES,
    _infer_onnx_action_required,
    _resolve_default_model_path,
)


def test_default_candidates_exclude_causallm_artifacts() -> None:
    assert _DEFAULT_MODEL_CANDIDATES == (Path("models/model_int8.onnx"),)


def test_stray_causallm_artifact_is_not_auto_discovered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    models_dir = tmp_path / "models"
    models_dir.mkdir()
    (models_dir / "model.onnx").write_bytes(b"qwen-causallm")
    (models_dir / "generation_config.json").write_text("{}", encoding="utf-8")

    resolved = _resolve_default_model_path(None)

    assert resolved == Path("models/model_int8.onnx")
    assert resolved != Path("models/model.onnx")


def test_missing_model_action_points_only_to_calibrated_int8() -> None:
    action = _infer_onnx_action_required("default ONNX model not found")

    assert "models/model_int8.onnx" in action
    assert "models/model.onnx" not in action
