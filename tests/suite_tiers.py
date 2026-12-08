"""
Test suite tier definitions (IMP-0054 / ADR-046).

``SLOW_TEST_FILES`` lists the measured E2E/pipeline files that run nested pytest
subprocesses (empirically the top-40 in ``pytest --durations``; ~190s of the ~237s
local suite). They receive the ``slow`` marker automatically so the pre-push gate
can run the fast tier (``-m "not slow"``) while CI keeps executing the full suite.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

SLOW_TEST_FILES: frozenset[str] = frozenset(
    {
        "test_auto_wiring_integrity.py",
        "test_autonomous_runner.py",
        "test_adversarial_dialectical_loop.py",
        "test_hook_resilience_and_rule_triggers.py",
        "test_doctor.py",
        "test_system_one_benchmark.py",
        "test_staff_mentor_engine.py",
        "test_frontier_advisor_and_gates.py",
        "test_cli.py",
        "test_runtime_honesty_and_wiring.py",
        "test_surgical_runner.py",
        "test_concurrency_thread_safety.py",
        "test_complete_pipeline_phases.py",
        "test_connected_e2e_pipeline.py",
        "test_proactive_pipeline.py",
        "test_preinvocation_redteam_and_mcp_dialectic.py",
        "test_metaprompt_engine.py",
        "test_self_heal_workflow.py",
        "test_p3_immutability_and_skills_curation.py",
        "test_impact.py",
        "test_imp0031_mutation_sandbox.py",
        "test_swarm_coordinator.py",
    }
)


def apply_tier_markers(items: Iterable[Any]) -> None:
    """Attach the ``slow`` marker to items whose file is in SLOW_TEST_FILES."""
    import pytest

    for item in items:
        path_name = Path(str(getattr(item, "fspath", ""))).name
        if path_name in SLOW_TEST_FILES:
            item.add_marker(pytest.mark.slow)


__all__ = ["SLOW_TEST_FILES", "apply_tier_markers"]
