"""
Domain Command Modules for Corporate Engineer CLI.
Decomposed modular commands conforming to ADR-026 / IMP-0023.
"""

from __future__ import annotations

from corporate_engineer.cli.commands import (
    evaluation,
    lora,
    mcp,
    orchestrator,
    pr,
    prompt,
    quality,
    rag,
    sysinit,
    system_one,
    telemetry,
)

__all__ = [
    "evaluation",
    "lora",
    "mcp",
    "orchestrator",
    "pr",
    "prompt",
    "quality",
    "rag",
    "sysinit",
    "system_one",
    "telemetry",
]
