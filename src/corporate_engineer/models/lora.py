"""Lora DTOs of corporate-engineer, re-exported by ``corporate_engineer.models``.

Split by domain for IMP-0072 / ADR-061; the package ``__init__`` preserves the full
historical import surface.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import Field

from corporate_engineer.models.base import _FrozenDTO


class LoraDomain(str, Enum):
    MOTION_REMOTION = "MOTION_REMOTION"
    MOTION_MANIM = "MOTION_MANIM"
    MOTION_BLENDER = "MOTION_BLENDER"
    TOOL_CALLING = "TOOL_CALLING"


class LoraTrainingSample(_FrozenDTO):
    id: str
    domain: LoraDomain
    system_instruction: str = ""
    user_prompt: str
    target_response: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    is_valid: bool = True
    syntax_errors: list[str] = Field(default_factory=list)


class LoraDatasetConfig(_FrozenDTO):
    domains: list[LoraDomain] = Field(
        default_factory=lambda: [
            LoraDomain.MOTION_REMOTION,
            LoraDomain.MOTION_MANIM,
            LoraDomain.MOTION_BLENDER,
            LoraDomain.TOOL_CALLING,
        ]
    )
    samples_per_domain: int = 10
    train_split_ratio: float = Field(default=0.8, gt=0.0, lt=1.0)
    seed: int = 42
    sanitize_secrets: bool = True
    darkfactory_aesthetic: bool = True


class LoraValidationReport(_FrozenDTO):
    total_samples: int
    valid_samples: int
    invalid_samples: int
    domain_breakdown: dict[str, int] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
    is_approved: bool = True


class LoraExportResult(_FrozenDTO):
    train_file: str
    validation_file: str
    train_count: int
    validation_count: int
    estimated_tokens: int
    success: bool = True
    sanitized_secrets_count: int = 0
