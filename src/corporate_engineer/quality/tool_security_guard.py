"""
PreToolUse Zero-Secret Guard (IMP-0025).
Intercepts tool executions (write_file, edit_file, run_command) before they touch disk or shell
to prevent leakage of API keys, tokens, and private credentials.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

try:
    from corporate_engineer.quality.secret_scanner import (
        SAFE_PLACEHOLDERS,
        SECRET_PATTERNS,
        CanonicalSecretScanner,
    )
except ImportError:
    SECRET_PATTERNS = [
        ("Private Key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----")),
        (
            "AWS Access Key ID",
            re.compile(r"\b(?:A3T[A-Z0-9]|AKIA|AGPA|AIDA|AROA|AIPA|ANPA|ANVA|ASIA)[A-Z0-9]{16,}\b"),
        ),
        (
            "GitHub Personal Access Token",
            re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}\b"),
        ),
        ("GitLab Personal Access Token", re.compile(r"\bglpat-[0-9a-zA-Z_\-]{20,}\b")),
        (
            "OpenAI API Key",
            re.compile(r"\bsk-(?!ant-)(?:proj-|svcacct-|live-)?[A-Za-z0-9_\-]{32,}\b"),
        ),
        (
            "Anthropic API Key",
            re.compile(r"\bsk-ant-(?:api\d{2}-)?[A-Za-z0-9_\-]{32,}\b"),
        ),
        ("Google Gemini/Cloud API Key", re.compile(r"\bAIzaSy[A-Za-z0-9_\-]{33}\b")),
        ("Slack Token", re.compile(r"\bxox[baprs]-[0-9]{10,13}-[a-zA-Z0-9]{24,}\b")),
        ("Stripe API Key", re.compile(r"\b(?:sk|rk)_(?:live|test)_[0-9a-zA-Z]{24,}\b")),
        (
            "Generic Hardcoded Secret",
            re.compile(
                r"""(?i)(?:api_key|secret_key|client_secret|db_password|access_token)\s*[:=]\s*["']([A-Za-z0-9_\-\.\$]{16,})["']"""
            ),
        ),
    ]

    SAFE_PLACEHOLDERS = [
        "your_api_key",
        "example_key",
        "your_example",
        "<api_key>",
        "placeholder",
        "fake_",
        "xxx",
        "dummy",
        "test_key",
        "test_api_key",
        "mock",
        "[REDACTED_SECRET]",
    ]

    class CanonicalSecretScanner:  # type: ignore[no-redef]
        def __init__(
            self,
            patterns: list[tuple[str, re.Pattern[str]]] | None = None,
            safe_placeholders: list[str] | None = None,
        ) -> None:
            self.patterns = patterns or SECRET_PATTERNS
            self.safe_placeholders = safe_placeholders or SAFE_PLACEHOLDERS

        def is_safe_line(self, line: str) -> bool:
            lowered = line.lower()
            return any(p in lowered for p in self.safe_placeholders)

        def mask_secret(self, raw_secret: str) -> str:
            if len(raw_secret) > 8:
                return raw_secret[:4] + "*" * (len(raw_secret) - 8) + raw_secret[-4:]
            return "***"

        def scan_text(self, text: str, source_identifier: str = "") -> list[dict[str, Any]]:
            findings: list[dict[str, Any]] = []
            for line_num, line in enumerate(text.splitlines(), start=1):
                if self.is_safe_line(line):
                    continue
                for rule_name, pattern in self.patterns:
                    match = pattern.search(line)
                    if match:
                        matched_str = match.group(0)
                        findings.append(
                            {
                                "file": source_identifier,
                                "line": line_num,
                                "rule_name": rule_name,
                                "type": rule_name,
                                "masked_secret": self.mask_secret(matched_str),
                            }
                        )
                        break
            return findings


_scanner = CanonicalSecretScanner(patterns=SECRET_PATTERNS, safe_placeholders=SAFE_PLACEHOLDERS)

_DANGEROUS_COMMAND_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "Destructive Filesystem Wipe",
        re.compile(
            r"(?i)(?:\brm\s+-[rf]{1,2}[^\n]*\s+/(?:\s|$|--no-preserve-root)"
            r"|\bremove-item\b[^\n]*-recurse[^\n]*-force[^\n]*[a-z]:\\"
            r"|\bformat\s+[a-z]:)"
        ),
    ),
    (
        "Remote Pipe Shell Execution",
        re.compile(r"(?i)(?:curl|wget)[^\n|]+\|\s*(?:sh|bash|zsh|pwsh|powershell)"),
    ),
    (
        "PowerShell Encoded/Remote Exec",
        re.compile(
            r"(?i)(?:\biex\s*\(|invoke-expression\b[^\n]*(?:irm|iwr|invoke-webrequest|downloadstring)"
            r"|-encodedcommand\b)"
        ),
    ),
)


_MEDIUM_RISK_COMMAND_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Force Push", re.compile(r"(?i)\bgit\s+push\b[^\n]*\s--force(?:-with-lease)?\b")),
    ("Skip Verification", re.compile(r"(?i)\bgit\s+(?:commit|push)\b[^\n]*\s--no-verify\b")),
    ("Broad Permission Change", re.compile(r"(?i)\bchmod\s+777\b")),
)


def _resolve_mode(workspace_root: str | Path | None = None) -> str:
    try:
        from corporate_engineer.quality.init_bootstrap import load_enforcement_mode

        return load_enforcement_mode(workspace_root)
    except (ImportError, OSError, ValueError, TypeError, RuntimeError):
        return "strict"


def _mode_hint(mode: str) -> str:
    return (
        f" [enforcement={mode}] Ajuste consciente: .corp/config.json mode=advisory|guarded|strict "
        "ou env CORP_ENFORCEMENT_MODE."
    )


def _check_medium_risk(full_text: str, tool_name: str, mode: str) -> dict[str, Any] | None:
    for rule_name, pattern in _MEDIUM_RISK_COMMAND_PATTERNS:
        if not pattern.search(full_text):
            continue
        if mode in {"guarded", "strict"}:
            return {
                "decision": "deny",
                "mode": mode,
                "risk": "MEDIUM",
                "reason": (
                    f"Policy Guard: Bloqueado padrão de risco médio ({rule_name}) "
                    f"na ferramenta `{tool_name}`." + _mode_hint(mode)
                ),
            }
        return {
            "decision": "allow",
            "mode": mode,
            "risk": "MEDIUM",
            "reason": (
                f"Policy Guard (advisory): padrão de risco médio detectado ({rule_name}) "
                f"em `{tool_name}`; permitido em advisory, mas revise antes de prosseguir."
                + _mode_hint(mode)
            ),
        }
    return None


def evaluate_tool_security(
    payload: dict[str, Any],
    router: Any | None = None,
    enable_semantic_guard: bool = False,
    workspace_root: str | Path | None = None,
) -> dict[str, Any]:
    """
    Avalia a segurança de uma chamada de ferramenta no evento PreToolUse.
    Camada 1 (Hard Block): CanonicalSecretScanner + padrões destrutivos determinísticos.
    Camada 2 (Seletiva): Sistema 1 para comandos/payloads suspeitos sem match literal.
    IMP-0143: enforcement mode (advisory/guarded/strict) annotates decisions; safety-floor
    HIGH risks (secrets/destructive commands) remain blocked in all modes.
    """
    tool_call = payload.get("toolCall", {})
    tool_name = tool_call.get("name", "")
    args = tool_call.get("args", {})
    mode = _resolve_mode(workspace_root)

    content_to_check: list[str] = []
    if "Content" in args:
        content_to_check.append(str(args["Content"]))
    if "Replacement" in args:
        content_to_check.append(str(args["Replacement"]))
    if "CommandLine" in args:
        content_to_check.append(str(args["CommandLine"]))

    full_text = "\n".join(content_to_check)
    if not full_text:
        return {"decision": "allow", "mode": mode}

    # Camada 1A (safety floor): segredos/credenciais - bloqueio em todos os modos.
    findings = _scanner.scan_text(full_text)
    if findings:
        first = findings[0]
        rule_name = first.get("rule_name", "Secret")
        masked = first.get("masked_secret", "***")
        return {
            "decision": "deny",
            "mode": mode,
            "risk": "HIGH",
            "reason": (
                f"Zero-Secret Guard: Bloqueada tentativa de escrita de credencial exposta "
                f"({rule_name}: {masked}) na ferramenta `{tool_name}`. "
                "Nunca persista credenciais ou tokens em código fonte!" + _mode_hint(mode)
            ),
        }

    # Camada 1B (safety floor): comandos destrutivos / remote-pipe execution.
    for rule_name, pattern in _DANGEROUS_COMMAND_PATTERNS:
        if pattern.search(full_text):
            return {
                "decision": "deny",
                "mode": mode,
                "risk": "HIGH",
                "reason": (
                    f"Destructive Command Guard: Bloqueado padrão crítico ({rule_name}) "
                    f"na ferramenta `{tool_name}`." + _mode_hint(mode)
                ),
            }

    # Camada 1C (matriz por modo): riscos médios.
    medium = _check_medium_risk(full_text, tool_name, mode)
    if medium is not None:
        return medium

    # Camada 2 (Complementar Seletiva): avaliação semântica via Sistema 1
    if enable_semantic_guard and router is not None:
        try:
            verdict = router.classify_tool_safety(tool_name=str(tool_name), payload_text=full_text)
            if verdict.decision and verdict.probability >= 0.70:
                return {
                    "decision": "deny",
                    "mode": mode,
                    "risk": "HIGH",
                    "reason": (
                        f"Semantic Tool Guard ({verdict.engine_name}, prob={verdict.probability:.2f}): "
                        f"Bloqueada operação potencialmente insegura em `{tool_name}`."
                        + _mode_hint(mode)
                    ),
                }
        except (RuntimeError, ValueError, TypeError, OSError, AttributeError):
            return {"decision": "allow", "mode": mode}

    return {"decision": "allow", "mode": mode}
