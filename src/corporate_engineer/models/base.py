"""Base DTOs of corporate-engineer, re-exported by ``corporate_engineer.models``.

Split by domain for IMP-0072 / ADR-061; the package ``__init__`` preserves the full
historical import surface.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class _FrozenDTO(BaseModel):
    """Base contract/report/state DTO enforcing strict Pydantic v2 immutability (IMP-0040)."""

    model_config = ConfigDict(frozen=True)
