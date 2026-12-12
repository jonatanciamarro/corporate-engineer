"""
Shift-Left TDD suite for IMP-0073 / ADR-061 (adversarial target):
- The public (and private) import surface of `orchestrator.adversarial` is frozen.
- The module is split by stage into `adversarial_rules`, `adversarial_red_team` and
  `adversarial_coordination`, each within the structural budget.
"""

from __future__ import annotations

import json
import os
import types
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
ADVERSARIAL_DIR = WORKSPACE_ROOT / "src" / "corporate_engineer" / "orchestrator"
GOLDEN_SURFACE = Path(__file__).resolve().parent / "golden" / "adversarial_public_surface.json"


def _surface() -> list[str]:
    from corporate_engineer.orchestrator import adversarial

    names: list[str] = []
    for name in dir(adversarial):
        value = getattr(adversarial, name)
        if isinstance(value, types.ModuleType):
            continue
        if (
            isinstance(value, type)
            and value.__module__.startswith("corporate_engineer.orchestrator.adversarial")
            or callable(value)
            and getattr(value, "__module__", "").startswith(
                "corporate_engineer.orchestrator.adversarial"
            )
            or isinstance(value, (int, str))
            and not isinstance(value, bool)
            and name.startswith("_")
        ):
            names.append(name)
    return sorted(names)


def test_adversarial_public_surface_is_frozen() -> None:
    snapshot = _surface()
    if os.environ.get("CORP_UPDATE_GOLDEN") == "1" or not GOLDEN_SURFACE.exists():
        GOLDEN_SURFACE.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN_SURFACE.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    assert snapshot == json.loads(GOLDEN_SURFACE.read_text(encoding="utf-8"))


def test_adversarial_is_split_by_stage_within_budget() -> None:
    stages = ["adversarial_rules", "adversarial_red_team", "adversarial_coordination"]
    sizes = {}
    for stage in stages:
        path = ADVERSARIAL_DIR / f"{stage}.py"
        assert path.is_file(), f"missing stage module {stage}.py"
        sizes[stage] = len(path.read_text(encoding="utf-8").splitlines())
    facade = ADVERSARIAL_DIR / "adversarial.py"
    sizes["adversarial"] = len(facade.read_text(encoding="utf-8").splitlines())
    oversized = {name: loc for name, loc in sizes.items() if loc > 800}
    assert not oversized, oversized


def test_stage_reexports_preserve_object_identity() -> None:
    from corporate_engineer.orchestrator import adversarial
    from corporate_engineer.orchestrator.adversarial_coordination import AdversarialLoopCoordinator
    from corporate_engineer.orchestrator.adversarial_red_team import AdversarialRedTeam

    assert adversarial.AdversarialRedTeam is AdversarialRedTeam
    assert adversarial.AdversarialLoopCoordinator is AdversarialLoopCoordinator
