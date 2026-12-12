"""Rag DTOs of corporate-engineer, re-exported by ``corporate_engineer.models``.

Split by domain for IMP-0072 / ADR-061; the package ``__init__`` preserves the full
historical import surface.
"""

from __future__ import annotations

from pydantic import Field

from corporate_engineer.models.base import _FrozenDTO


class ImpactNode(_FrozenDTO):
    symbol: str
    file_path: str
    depth: int = 1
    impact_type: str = "DIRECT"  # DIRECT | TRANSITIVE
    relationship: str = "CALLS"  # CALLS | IMPORTS | INHERITS


class BlastRadiusReport(_FrozenDTO):
    target: str
    target_type: str = "SYMBOL"  # SYMBOL | FILE
    total_impacted_files: int = 0
    total_impacted_symbols: int = 0
    impacted_nodes: list[ImpactNode] = Field(default_factory=list)
    affected_tests: list[str] = Field(default_factory=list)
    recommended_test_command: str = "pytest"
