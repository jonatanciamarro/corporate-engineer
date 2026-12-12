"""
Shift-Left TDD suite for IMP-0073 / ADR-061 (nli_engine target):
- ONNX runtime plumbing (session, cache, feed dict, scoring) lives in `nli_runtime.py`.
- `nli_engine.py` keeps the decision layer and re-exports the historical surface.
"""

from __future__ import annotations

import json
import os
import types
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
SYSTEM_ONE_DIR = WORKSPACE_ROOT / "src" / "corporate_engineer" / "system_one"
GOLDEN_SURFACE = Path(__file__).resolve().parent / "golden" / "nli_engine_public_surface.json"


def _surface() -> list[str]:
    from corporate_engineer.system_one import nli_engine

    names: list[str] = []
    for name in dir(nli_engine):
        value = getattr(nli_engine, name)
        if isinstance(value, types.ModuleType):
            continue
        if (
            isinstance(value, type)
            and value.__module__.startswith("corporate_engineer.system_one.nli")
            or callable(value)
            and getattr(value, "__module__", "").startswith("corporate_engineer.system_one.nli")
        ):
            names.append(name)
    return sorted(names)


def test_nli_engine_public_surface_is_frozen() -> None:
    snapshot = _surface()
    if os.environ.get("CORP_UPDATE_GOLDEN") == "1" or not GOLDEN_SURFACE.exists():
        GOLDEN_SURFACE.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN_SURFACE.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    assert snapshot == json.loads(GOLDEN_SURFACE.read_text(encoding="utf-8"))


def test_nli_runtime_split_within_budget() -> None:
    runtime = SYSTEM_ONE_DIR / "nli_runtime.py"
    engine = SYSTEM_ONE_DIR / "nli_engine.py"
    assert runtime.is_file(), "missing nli_runtime.py"
    for path in (runtime, engine):
        loc = len(path.read_text(encoding="utf-8").splitlines())
        assert loc <= 800, f"{path.name} is {loc} LOC"


def test_runtime_symbols_are_shared_not_duplicated() -> None:
    from corporate_engineer.system_one import nli_engine, nli_runtime

    assert nli_engine.clear_onnx_runtime_cache is nli_runtime.clear_onnx_runtime_cache
    assert nli_engine._softmax is nli_runtime._softmax
    from corporate_engineer.system_one.nli_engine import ONNXNLIDecisionEngine
    from corporate_engineer.system_one.nli_runtime import _ONNXRuntimeMixin

    assert issubclass(ONNXNLIDecisionEngine, _ONNXRuntimeMixin)
