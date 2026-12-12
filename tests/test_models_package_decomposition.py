"""
Shift-Left TDD suite for IMP-0072 / ADR-061:
- `models.py` becomes a `models/` package split by domain.
- The historical public surface (`from corporate_engineer.models import X`) is
  preserved name-for-name and object-for-object (no duplicate class definitions).
- No submodule exceeds the structural budget.
"""

from __future__ import annotations

import json
import os
import types
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
GOLDEN_SURFACE = Path(__file__).resolve().parent / "golden" / "models_public_surface.json"


def _dto_surface() -> list[str]:
    """Public DTO classes and constants exposed by the models package."""
    from corporate_engineer import models

    names: list[str] = []
    for name in dir(models):
        value = getattr(models, name)
        if name.startswith("_") or isinstance(value, types.ModuleType):
            continue
        if (
            isinstance(value, type)
            and value.__module__.startswith("corporate_engineer.models")
            or isinstance(value, (int, float))
            and not isinstance(value, bool)
        ):
            names.append(name)
    return sorted(names)


def test_models_public_surface_is_frozen() -> None:
    snapshot = _dto_surface()
    if os.environ.get("CORP_UPDATE_GOLDEN") == "1" or not GOLDEN_SURFACE.exists():
        GOLDEN_SURFACE.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN_SURFACE.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    assert snapshot == json.loads(GOLDEN_SURFACE.read_text(encoding="utf-8"))


def test_models_is_a_package_with_domain_modules() -> None:
    from corporate_engineer import models

    assert hasattr(models, "__path__"), "models must be a package after IMP-0072"
    package_dir = Path(models.__path__[0])
    expected = {
        "adversarial",
        "base",
        "eval",
        "lora",
        "mcp",
        "orchestration",
        "quality",
        "rag",
        "system_one",
        "telemetry",
    }
    present = {path.stem for path in package_dir.glob("*.py")}
    assert expected <= present, expected - present


def test_reexports_preserve_object_identity() -> None:
    from corporate_engineer import models
    from corporate_engineer.models.base import _FrozenDTO
    from corporate_engineer.models.orchestration import AgentState

    assert models._FrozenDTO is _FrozenDTO
    assert models.AgentState is AgentState


def test_no_models_submodule_exceeds_structural_budget() -> None:
    from corporate_engineer import models

    package_dir = Path(models.__path__[0])
    oversized = {
        path.name: len(path.read_text(encoding="utf-8").splitlines())
        for path in package_dir.glob("*.py")
        if len(path.read_text(encoding="utf-8").splitlines()) > 800
    }
    assert not oversized, oversized
