"""Data classification, redaction and destructive-action safe mode (IMP-0145).

Three responsibilities, all deterministic and dependency-light:

1. Classify text as ``PUBLIC`` / ``INTERNAL`` (PII) / ``SECRET`` and redact it.
2. Provide :class:`RedactingLogFilter` so log records never keep secrets in clear.
3. Evaluate destructive operations (delete/database/migration/infra-prod) under a
   safe mode: ``advisory`` (warn+allow), ``confirm`` (human confirmation required,
   the default) or ``strict`` (blocked outright).

The module never executes the inspected command; it only classifies strings.
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from corporate_engineer.quality.secret_scanner import (
    SECRET_PATTERNS,
    CanonicalSecretScanner,
)

DataClassification = Literal["PUBLIC", "INTERNAL", "SECRET"]
SafeMode = Literal["advisory", "confirm", "strict"]

DEFAULT_SAFE_MODE: SafeMode = "confirm"
_SAFE_MODES: frozenset[str] = frozenset({"advisory", "confirm", "strict"})

_SCANNER = CanonicalSecretScanner(patterns=SECRET_PATTERNS)

# --- PII patterns (LGPD-style minimal set) ---------------------------------
_EMAIL_RE = re.compile(r"([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
_CPF_RE = re.compile(r"\b(\d{3})\.(\d{3})\.(\d{3})-(\d{2})\b")


class DataFinding(BaseModel):
    """One detected secret or PII occurrence class."""

    model_config = ConfigDict(frozen=True)

    kind: str  # "secret" | "pii"
    rule: str
    classification: DataClassification
    masked: str = ""


class ClassificationResult(BaseModel):
    """Classification + redacted form of a text payload."""

    model_config = ConfigDict(frozen=True)

    classification: DataClassification
    findings: tuple[DataFinding, ...] = ()
    redacted_text: str = ""


class SafeActionDecision(BaseModel):
    """Decision for a potentially destructive command/action."""

    model_config = ConfigDict(frozen=True)

    allowed: bool
    mode: SafeMode
    category: str
    requires_confirmation: bool
    reason: str
    remediation: str = ""
    command: str = ""


def load_safe_mode(workspace: Path | str | None = None) -> SafeMode:
    """Resolve safe mode: ``CORP_SAFE_MODE`` env > ``.corp/config.json`` > confirm.

    An explicitly set but invalid env value fails closed to the built-in default
    (``confirm``) instead of silently inheriting a weaker config file.
    """
    env_raw = os.environ.get("CORP_SAFE_MODE")
    if env_raw is not None:
        env = env_raw.strip().lower()
        if env in _SAFE_MODES:
            return env  # type: ignore[return-value]
        return DEFAULT_SAFE_MODE

    root = Path(workspace).resolve() if workspace else Path.cwd().resolve()
    config_path = root / ".corp" / "config.json"
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return DEFAULT_SAFE_MODE
    mode = str((data or {}).get("safe_mode", "")).strip().lower() if isinstance(data, dict) else ""
    return mode if mode in _SAFE_MODES else DEFAULT_SAFE_MODE  # type: ignore[return-value]


def _redact_secrets(text: str) -> tuple[str, list[DataFinding]]:
    findings: list[DataFinding] = []
    seen: set[str] = set()
    for rule_name, pattern in SECRET_PATTERNS:
        if pattern.search(text) and rule_name not in seen:
            seen.add(rule_name)
            match = pattern.search(text)
            masked = _SCANNER.mask_secret(match.group(0)) if match else "***"
            findings.append(
                DataFinding(kind="secret", rule=rule_name, classification="SECRET", masked=masked)
            )

    def _mask_match(match: re.Match[str]) -> str:
        return _SCANNER.mask_secret(match.group(0))

    redacted = text
    for _rule_name, pattern in SECRET_PATTERNS:
        redacted = pattern.sub(_mask_match, redacted)
    return redacted, findings


def _redact_pii(text: str) -> tuple[str, list[DataFinding]]:
    findings: list[DataFinding] = []

    def _email_repl(match: re.Match[str]) -> str:
        findings.append(
            DataFinding(
                kind="pii", rule="Email", classification="INTERNAL", masked="***@" + match.group(2)
            )
        )
        return f"{match.group(1)}***@{match.group(2)}"

    redacted = _EMAIL_RE.sub(_email_repl, text)

    def _cpf_repl(match: re.Match[str]) -> str:
        findings.append(
            DataFinding(
                kind="pii",
                rule="CPF",
                classification="INTERNAL",
                masked=f"***.***.***-{match.group(4)}",
            )
        )
        return f"***.***.***-{match.group(4)}"

    redacted = _CPF_RE.sub(_cpf_repl, redacted)
    return redacted, findings


def classify_text(text: str) -> ClassificationResult:
    """Classify ``text`` and return it redacted. Never returns the raw secret."""
    secret_redacted, secret_findings = _redact_secrets(text)
    fully_redacted, pii_findings = _redact_pii(secret_redacted)
    findings = tuple(secret_findings + pii_findings)
    if secret_findings:
        classification: DataClassification = "SECRET"
    elif pii_findings:
        classification = "INTERNAL"
    else:
        classification = "PUBLIC"
    return ClassificationResult(
        classification=classification,
        findings=findings,
        redacted_text=fully_redacted,
    )


def redact_text(text: str) -> str:
    """Return ``text`` with secrets and PII masked."""
    return classify_text(text).redacted_text


class RedactingLogFilter(logging.Filter):
    """Logging filter that rewrites the rendered message through :func:`redact_text`."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            original = record.getMessage()
            redacted = redact_text(original)
            if redacted != original:
                record.msg = redacted
                record.args = ()
        except (RuntimeError, ValueError, TypeError):
            # Logging must never raise into the application; leave record intact.
            return True
        return True


# --- Destructive action detection ------------------------------------------
_DESTRUCTIVE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("filesystem_delete", re.compile(r"(?i)\brm\s+-[a-z]*[rf]")),
    ("filesystem_delete", re.compile(r"(?i)\bremove-item\b[^\n]*-recurse")),
    ("filesystem_delete", re.compile(r"(?i)\brmtree\s*\(")),
    ("database", re.compile(r"(?i)\bdrop\s+(?:table|database|schema)\b")),
    ("database", re.compile(r"(?i)\btruncate\s+(?:table\s+)?")),
    ("migration", re.compile(r"(?i)\balembic\s+downgrade\b")),
    ("migration", re.compile(r"(?i)\bprisma\s+migrate\s+reset\b")),
    ("migration", re.compile(r"(?i)\bflyway\s+clean\b")),
    ("infra_prod", re.compile(r"(?i)\bterraform\s+destroy\b")),
    ("infra_prod", re.compile(r"(?i)\bkubectl\s+delete\s+(?:namespace|ns)\b")),
    ("infra_prod", re.compile(r"(?i)\bhelm\s+uninstall\b")),
    ("infra_prod", re.compile(r"(?i)\bterminate-instances\b")),
    ("infra_prod", re.compile(r"(?i)\bdeploy\b[^\n]*(?:--prod|--production|\bproduction\b)")),
)

_DELETE_FROM_RE = re.compile(r"(?i)\bdelete\s+from\b")
_WHERE_RE = re.compile(r"(?i)\bwhere\b")


def detect_destructive_category(command: str) -> str:
    """Return the destructive category of a command string, or ``none``."""
    for category, pattern in _DESTRUCTIVE_PATTERNS:
        if pattern.search(command):
            return category
    if _DELETE_FROM_RE.search(command) and not _WHERE_RE.search(command):
        return "database"
    return "none"


def evaluate_safe_action(
    command: str,
    *,
    mode: SafeMode | str | None = None,
    confirmed: bool = False,
    workspace: Path | str | None = None,
) -> SafeActionDecision:
    """Evaluate a destructive command under the active safe mode."""
    active_mode = mode if mode in _SAFE_MODES else load_safe_mode(workspace)
    category = detect_destructive_category(command)

    if category == "none":
        return SafeActionDecision(
            allowed=True,
            mode=active_mode,  # type: ignore[arg-type]
            category="none",
            requires_confirmation=False,
            reason="Nenhum padrao destrutivo detectado.",
            command=command,
        )

    if active_mode == "advisory":
        return SafeActionDecision(
            allowed=True,
            mode="advisory",
            category=category,
            requires_confirmation=False,
            reason=(
                f"[ADVISORY] Acao destrutiva ({category}) detectada; permitida em modo advisory. "
                "Revise antes de executar."
            ),
            remediation="Use safe_mode=confirm para exigir confirmacao humana.",
            command=command,
        )

    if active_mode == "strict":
        return SafeActionDecision(
            allowed=False,
            mode="strict",
            category=category,
            requires_confirmation=False,
            reason=f"[STRICT] Acao destrutiva ({category}) bloqueada pelo safe-mode.",
            remediation="Execute manualmente em ambiente autorizado ou ajuste .corp/config.json safe_mode.",
            command=command,
        )

    # confirm (default)
    if confirmed:
        return SafeActionDecision(
            allowed=True,
            mode="confirm",
            category=category,
            requires_confirmation=True,
            reason=f"Acao destrutiva ({category}) confirmada por humano.",
            command=command,
        )
    return SafeActionDecision(
        allowed=False,
        mode="confirm",
        category=category,
        requires_confirmation=True,
        reason=f"[CONFIRM] Acao destrutiva ({category}) requer confirmacao humana explicita.",
        remediation=(
            "Revise o comando e os backups; re-execute com confirmacao explicita "
            "(CLI: --confirm; API: confirmed=True)."
        ),
        command=command,
    )


__all__ = [
    "ClassificationResult",
    "DataFinding",
    "RedactingLogFilter",
    "SafeActionDecision",
    "classify_text",
    "detect_destructive_category",
    "evaluate_safe_action",
    "load_safe_mode",
    "redact_text",
]
