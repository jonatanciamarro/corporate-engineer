"""
Tri-Phase Adversarial Loop Engine (IMP-0026 / ADR-028).
Dialectical architecture: Phase 1.5 Red Team Attack -> Phase 1.6 Transcendence -> Phase 1.7 Re-Verification.
"""

from __future__ import annotations

import ast
import hashlib
import inspect
import json
import logging
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from corporate_engineer.models.adversarial import (
    AdversarialEvidenceKind,
    AdversarialVerdict,
    ChaosExecutionResult,
    ChaosExecutionStatus,
    ChaosProbeKind,
    ChaosTestCase,
    DialecticalLoopResult,
    EvidenceRecord,
    EvidenceRecordKind,
    HardeningProbe,
    ProbeOutcome,
    RedTeamAttackReport,
    RedTeamThreatCategory,
    RedTeamVerdictStatus,
    RedTeamVulnerability,
    RedTeamVulnerabilitySeverity,
    TranscendenceHardening,
    TranscendencePlan,
)
from corporate_engineer.telemetry.fallback import emit_fallback_event

logger = logging.getLogger(__name__)

# Heuristic threat pattern definitions across 5 corporate axes
_THREAT_RULES: list[dict[str, Any]] = [
    {
        "category": RedTeamThreatCategory.CONCURRENCY,
        "patterns": (
            [r"threads?\b", r"concorr[eê]ncia\b", r"concorrentes?\b", r"workers?\b"]
            + [r"sem\s+controle\s+de\s+lock", r"sem\s+locks?", r"race\s+conditions?"]
            + [r"deadlocks?", r"pool\s+de\s+workers"]
        ),
        "severity": RedTeamVulnerabilitySeverity.CRITICAL,
        "title": "Vulnerabilidade Crítica de Concorrência e Race Condition",
        "description": "Threads ou workers assíncronos operando em concorrência sem isolamento ou mecanismos reentrantes de sincronização.",
        "attack_vector": "Sobrecarga concorrente resultando em corrupção de estado compartilhado ou deadlocks em tempo de execução.",
        "target_component": "threading / worker pool",
    },
    {
        "category": RedTeamThreatCategory.FAULT_TOLERANCE,
        "patterns": (
            [r"sem\s+fallback\b", r"sem\s+tratamento\s+de\s+erro", r"ponto\s+[uú]nico\s+de\s+falha"]
            + [r"spof\b", r"sem\s+rollback\b", r"falha\s+catastr[oó]fica", r"revers[aã]o\s+ausente"]
        ),
        "severity": RedTeamVulnerabilitySeverity.HIGH,
        "title": "Ponto Único de Falha (SPOF) e Ausência de Mecanismo de Rollback",
        "description": "Fluxo crítico sem contingência, fallback determinístico ou reversão atômica de arquivos e estado em caso de aborto.",
        "attack_vector": "Injeção de falha inesperada em nó intermediário deixando o repositório em estado inconsistente.",
        "target_component": "fault tolerance & rollback sandbox",
    },
    {
        "category": RedTeamThreatCategory.PRIVILEGE_MCP,
        "patterns": (
            [r"privil[eé]gios?\s+de\s+root", r"root\s+no\s+servidor", r"sem\s+circuit\s+breaker"]
            + [r"ferramentas?\s+sem\s+limite", r"permiss[oõ]es?\s+excessivas?"]
            + [r"credenciais?\s+expostas?", r"tokens?\s+abertos?"]
        ),
        "severity": RedTeamVulnerabilitySeverity.CRITICAL,
        "title": "Privilégios Excessivos e Ausência de Circuit Breaker em Ferramentas MCP",
        "description": "Execução de ferramentas de sistema/MCP sem isolamento de privilégio, limites de escopo ou Circuit Breakers por ferramenta.",
        "attack_vector": "Esgotamento de quota, loops infinitos de chamadas ou vazamento de credenciais através de payloads não sanitizados.",
        "target_component": "mcp client / tool hub",
    },
    {
        "category": RedTeamThreatCategory.NETWORK_TIMEOUTS,
        "patterns": (
            [r"sem\s+configurar\s+timeout", r"sem\s+timeout\b", r"endpoints?\s+externos?\s+sem"]
            + [r"subprocess\s+sem\s+timeout", r"processos?\s+travados?"]
            + [r"swallowing\s+silencioso", r"engolir\s+erros?"]
        ),
        "severity": RedTeamVulnerabilitySeverity.HIGH,
        "title": "Timeouts Indefinidos em Rede/Subprocessos e Erros Silenciosos",
        "description": "Chamadas de rede HTTP ou subprocessos executando sem limites de tempo (timeouts) ou suprimindo exceções silenciosamente.",
        "attack_vector": "Atrasos no remote git ou APIs externas congelando o orquestrador permanentemente.",
        "target_component": "network client / subprocess runner",
    },
    {
        "category": RedTeamThreatCategory.DATA_INTEGRITY,
        "patterns": (
            [r"dicion[aá]rios?\s+mut[aá]veis?", r"sem\s+valida[cç][aã]o\s+de\s+esquema"]
            + [r"sem\s+pydantic", r"muta[cç][aã]o\s+in-place", r"par[aâ]metros?\s+soltos?"]
            + [r"any\s+sem\s+tipo"]
        ),
        "severity": RedTeamVulnerabilitySeverity.HIGH,
        "title": "Mutabilidade In-Place e Ausência de Contratos Tipados Pydantic v2",
        "description": "Manipulação de estruturas de dados mutáveis sem validação de tipos ou esquemas formais, contrariando o princípio da imutabilidade.",
        "attack_vector": "Injeção de payloads com tipos incompatíveis corrompendo estados internos sem acionar falha rápida.",
        "target_component": "models & data contracts",
    },
]

# IMP-0060 / ADR-055: bilingual (PT/EN) threat vocabulary. The heuristic layer
# must never depend on the natural language of the plan.
_EN_THREAT_PATTERNS: dict[RedTeamThreatCategory, tuple[str, ...]] = {
    RedTeamThreatCategory.CONCURRENCY: (
        r"race\s+conditions?",
        r"\bdeadlocks?\b",
        r"without\s+(?:a\s+)?lock",
        r"no\s+locking",
        r"unsynchroni[sz]ed",
        r"shared\s+mutable\s+state",
    ),
    RedTeamThreatCategory.FAULT_TOLERANCE: (
        r"single\s+point\s+of\s+failure",
        r"\bspof\b",
        r"no\s+(?:fallback|rollback)",
        r"without\s+(?:a\s+)?(?:fallback|rollback)",
    ),
    RedTeamThreatCategory.PRIVILEGE_MCP: (
        r"root\s+privileges?",
        r"(?:no|without\s+(?:a\s+)?)circuit\s+breaker",
        r"excessive\s+permissions?",
        r"exposed\s+(?:credentials?|tokens?)",
    ),
    RedTeamThreatCategory.NETWORK_TIMEOUTS: (
        r"without\s+(?:a\s+)?timeout",
        r"no\s+timeouts?",
        r"missing\s+timeout",
        r"swallow(?:ing|ed)?\s+(?:errors?|exceptions?)",
    ),
    RedTeamThreatCategory.DATA_INTEGRITY: (
        r"mutable\s+(?:dicts?|dictionaries|state)",
        r"(?:without|no)\s+(?:schema\s+)?validation",
        r"in-?place\s+mutation",
        r"untyped\s+dict",
    ),
}


def _patterns_for(rule: dict[str, Any]) -> tuple[str, ...]:
    """All heuristic patterns (PT + EN) for one threat rule."""
    return tuple(rule["patterns"]) + _EN_THREAT_PATTERNS.get(rule["category"], ())


# Transcendence strategy dictionary mapping threat categories to structural invariants
_TRANSCENDENCE_STRATEGIES: dict[RedTeamThreatCategory, dict[str, str]] = {
    RedTeamThreatCategory.CONCURRENCY: {
        "strategy": "Sincronização Reentrante e Concorrência Segura",
        "invariant": "Todo acesso concorrente a estado compartilhado deve ser protegido por threading.RLock() e estruturas imutáveis.",
        "mechanism": "threading.RLock() + ContextVars com isolamento atômico de workers.",
    },
    RedTeamThreatCategory.FAULT_TOLERANCE: {
        "strategy": "Sandboxing Atômico e Fallback Determinístico",
        "invariant": "Toda mutação em disco deve operar sob AtomicFileSandbox garantindo reversão determinística via atexit/sinais.",
        "mechanism": "AtomicFileSandbox + Fallback defensivo com logging explícito de incidentes.",
    },
    RedTeamThreatCategory.PRIVILEGE_MCP: {
        "strategy": "Princípio do Menor Privilégio e Circuit Breakers por Ferramenta",
        "invariant": "Cada ferramenta MCP é encapsulada por CircuitBreaker individual com sanitização Zero-Secret Guard.",
        "mechanism": "CircuitBreaker com estados CLOSED/OPEN/HALF_OPEN + isolamento semântico via Sistema 1.",
    },
    RedTeamThreatCategory.NETWORK_TIMEOUTS: {
        "strategy": "Timeouts Explícitos e Tratamento Rigoroso de Exceções",
        "invariant": "Toda operação de I/O de rede ou subprocesso deve definir timeout estrito com tratamento explícito de TimeoutExpired.",
        "mechanism": "timeout=15.0s (configurável via env) + backoff exponencial e captura de exceções tipadas.",
    },
    RedTeamThreatCategory.DATA_INTEGRITY: {
        "strategy": "Contratos Tipados Estritos e Imutabilidade com Pydantic v2",
        "invariant": "Todas as estruturas de entrada e saída devem utilizar modelos Pydantic v2 validados e imutáveis.",
        "mechanism": "BaseModel Pydantic v2 com validação antecipada e cópias defensivas em updates.",
    },
}


_MAX_DIALECTICAL_ROUNDS = 2
_SEVERITY_RANK: dict[RedTeamVulnerabilitySeverity, int] = {
    RedTeamVulnerabilitySeverity.LOW: 0,
    RedTeamVulnerabilitySeverity.MEDIUM: 1,
    RedTeamVulnerabilitySeverity.HIGH: 2,
    RedTeamVulnerabilitySeverity.CRITICAL: 3,
}
_PLACEHOLDER_TOKENS: frozenset[str] = frozenset(
    {"", "todo", "tbd", "fixme", "xxx", "none", "null", "nil", "n/a", "na", "ok", "done"}
    | {"nenhum", "nenhuma", "vazio", "placeholder", "pending", "pendente", "stub", "mock"}
    | {"dummy", "skip", "skipped", "pass"}
)
_PLACEHOLDER_PATTERN = re.compile(r"\b(?:tbd|fixme|placeholder|not\s+implemented|a\s+definir)\b")
_TODO_PLACEHOLDER_RE = re.compile(r"\bTODO\b|\btodo\s*:")
_NEGATION_PREFIX_RE = re.compile(
    r"(?:sem\s+controle\s+de|sem\s+configurar|aus[eê]ncia\s+de|falta\s+de|"
    r"sem|n[aã]o|without|no|missing|lacking)\s+$"
)
_NEGATION_SUFFIX_RE = re.compile(
    r"^\s*(?:indefinid[oa]s?|ausentes?|missing|disabled|desabilitad[oa]s?|bypass)"
)

_BENIGN_TOPIC_PATTERNS: frozenset[str] = frozenset(
    {r"threads?\b", r"concorr[eê]ncia\b", r"concorrentes?\b", r"workers?\b", r"pool\s+de\s+workers"}
)
_CATEGORY_TITLE_PATTERNS: dict[RedTeamThreatCategory, tuple[str, ...]] = {
    RedTeamThreatCategory.CONCURRENCY: (r"concorr[eê]ncia", r"race\s+condition", r"deadlock"),
    RedTeamThreatCategory.FAULT_TOLERANCE: (
        (r"ponto\s+[uú]nico\s+de\s+falha", r"\bspof\b", r"rollback", r"fallback")
        + (r"toler[aâ]ncia",)
    ),
    RedTeamThreatCategory.PRIVILEGE_MCP: (
        (r"privil[eé]gios?\s+excessivos?", r"circuit\s+breaker", r"ferramentas?\s+mcp")
        + (r"credenciais?",)
    ),
    RedTeamThreatCategory.NETWORK_TIMEOUTS: (
        (r"timeouts?\s+indefinidos?", r"erros?\s+silenciosos?", r"subprocess")
        + (r"swallowing", r"\btimeout\b")
    ),
    RedTeamThreatCategory.DATA_INTEGRITY: (
        (r"mutabilidade\s+in-place", r"contratos?\s+tipados?", r"pydantic")
        + (r"imutabilidade", r"valida[cç][aã]o\s+de\s+esquema")
    ),
}
_CATEGORY_MITIGATION_SIGNALS: dict[RedTeamThreatCategory, tuple[str, ...]] = {
    RedTeamThreatCategory.CONCURRENCY: (
        ("rlock", "lock", "mutex", "semaphore", "semáforo", "contextvar", "contextvars")
        + ("atomic", "atômico", "atômica", "immutable", "imutável", "imutáveis")
        + ("reentrant", "reentrante", "thread-safe", "asyncio.lock")
    ),
    RedTeamThreatCategory.FAULT_TOLERANCE: (
        ("sandbox", "atomicfilesandbox", "fallback", "rollback", "reversão", "reversao")
        + ("contingência", "contingencia", "retry", "checkpoint", "atexit", "idempotent")
    ),
    RedTeamThreatCategory.PRIVILEGE_MCP: (
        ("circuitbreaker", "circuit breaker", "circuit_breaker", "menor privilégio")
        + ("menor privilegio", "least privilege", "zero-secret", "sanitização", "sanitizacao")
        + ("sanitize", "rbac", "allowlist", "whitelist", "rate limit", "quota")
        + ("escopo restrito", "poda semântica")
    ),
    RedTeamThreatCategory.NETWORK_TIMEOUTS: (
        ("timeout", "timeouts", "timeoutexpired", "backoff", "deadline")
        + ("cancellation", "cancelamento", "read_timeout", "connect_timeout")
    ),
    RedTeamThreatCategory.DATA_INTEGRITY: (
        ("pydantic", "basemodel", "frozen", "schema", "esquema", "validação", "validacao")
        + ("validation", "imutabilidade", "immutability", "cópia defensiva")
        + ("cópias defensivas", "deepcopy", "type hint", "contratos tipados", "strict")
    ),
}


@dataclass
class _ReVerifyContext:
    """Mutable accumulator confined to a single Phase 1.7 re_verify pass."""

    valid_invariants: list[str]
    residual_vulns: list[RedTeamVulnerability] = field(default_factory=list)
    mitigated_categories: set[RedTeamThreatCategory] = field(default_factory=set)
    seen_ids: set[str] = field(default_factory=set)
    checked_hardening_ids: set[int] = field(default_factory=set)
    counter: int = 1

    def next_id(self, preferred: str = "") -> str:
        """Allocate a unique residual vulnerability ID."""
        candidate = preferred.strip()
        if candidate and candidate not in self.seen_ids:
            self.seen_ids.add(candidate)
            return candidate
        while f"RESIDUAL-{self.counter:03d}" in self.seen_ids:
            self.counter += 1
        generated = f"RESIDUAL-{self.counter:03d}"
        self.seen_ids.add(generated)
        self.counter += 1
        return generated

    def add_from_vuln(
        self,
        vuln: RedTeamVulnerability,
        title: str,
        description: str,
        severity: RedTeamVulnerabilitySeverity | None = None,
    ) -> None:
        """Record a residual vulnerability derived from an attack finding."""
        self.residual_vulns.append(
            RedTeamVulnerability(
                id=self.next_id(vuln.id),
                category=vuln.category,
                severity=severity or vuln.severity,
                title=title,
                description=description,
                attack_vector=vuln.attack_vector,
                target_component=vuln.target_component,
            )
        )


def _compute_highest_severity(vulns: list[RedTeamVulnerability]) -> RedTeamVulnerabilitySeverity:
    """Return the highest severity present across a list of vulnerabilities."""
    if not vulns:
        return RedTeamVulnerabilitySeverity.LOW
    return max(vulns, key=lambda v: _SEVERITY_RANK[v.severity]).severity


def _is_blocking_severity(severity: RedTeamVulnerabilitySeverity) -> bool:
    """Determine whether the given severity blocks downstream execution."""
    return severity in (RedTeamVulnerabilitySeverity.CRITICAL, RedTeamVulnerabilitySeverity.HIGH)


def _is_placeholder_or_empty(text: str) -> bool:
    """Return True if text is empty, trivial, or uses a placeholder marker."""
    stripped = text.strip()
    if not stripped:
        return True
    normalized = stripped.lower().strip(".:;-!?[]()")
    if normalized in _PLACEHOLDER_TOKENS or len(normalized) < 4:
        return True
    return bool(_TODO_PLACEHOLDER_RE.search(stripped) or _PLACEHOLDER_PATTERN.search(normalized))


def _has_mitigation_signal(text: str, category: RedTeamThreatCategory) -> bool:
    """Verify text contains at least one positive, non-negated category control signal."""
    text_lower = text.lower()
    for signal in _CATEGORY_MITIGATION_SIGNALS.get(category, ()):
        for match in re.finditer(rf"\b{re.escape(signal)}\b", text_lower):
            prefix = text_lower[max(0, match.start() - 32) : match.start()]
            suffix = text_lower[match.end() : min(len(text_lower), match.end() + 24)]
            if not _NEGATION_PREFIX_RE.search(prefix) and not _NEGATION_SUFFIX_RE.search(suffix):
                return True
    return False


def _contains_non_negated(needle: str, haystack: str) -> bool:
    """Return True if needle appears at word/token boundaries without a negation prefix."""
    if needle == haystack:
        return not _NEGATION_PREFIX_RE.search(haystack)
    for match in re.finditer(rf"(?<!\w){re.escape(needle)}(?!\w)", haystack):
        prefix = haystack[max(0, match.start() - 32) : match.start()]
        if not _NEGATION_PREFIX_RE.search(prefix):
            return True
    return False


def _is_invariant_reflected(formal_invariant: str, valid_invariants: list[str]) -> bool:
    """Check whether a hardening's formal invariant is reflected in structural_invariants."""
    if _is_placeholder_or_empty(formal_invariant) or not valid_invariants:
        return False
    norm_target = " ".join(formal_invariant.lower().split())
    for inv in valid_invariants:
        norm_inv = " ".join(inv.lower().split())
        if _contains_non_negated(norm_target, norm_inv) or (
            len(norm_inv) >= 8 and _contains_non_negated(norm_inv, norm_target)
        ):
            return True
    return False


def _infer_category_from_text(text: str) -> RedTeamThreatCategory | None:
    """Infer a threat category from weakness/plan text using rules and title cues."""
    text_lower = text.lower()
    for rule in _THREAT_RULES:
        if rule["title"].lower() == text_lower.strip() or any(
            re.search(pattern, text_lower) for pattern in _patterns_for(rule)
        ):
            cat = rule["category"]
            return cat if isinstance(cat, RedTeamThreatCategory) else None
    for category, patterns in _CATEGORY_TITLE_PATTERNS.items():
        if any(re.search(pattern, text_lower) for pattern in patterns):
            return category
    return None


_CODE_BLOCK_RE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


@dataclass(frozen=True)
class _ASTFinding:
    """Structural finding extracted from a code block embedded in the plan."""

    category: RedTeamThreatCategory
    detail: str


def _extract_code_blocks(plan_text: str) -> list[str]:
    """Return fenced code blocks (python or unlabelled) from the plan text."""
    return [match.group(1) for match in _CODE_BLOCK_RE.finditer(plan_text)]


def _dotted_name(node: ast.AST) -> str:
    """Resolve ``a.b.c`` call targets into a dotted string."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def _has_kwarg(call: ast.Call, name: str) -> bool:
    return any(keyword.arg == name for keyword in call.keywords)


def _kwarg_is_true(call: ast.Call, name: str) -> bool:
    return any(
        keyword.arg == name
        and isinstance(keyword.value, ast.Constant)
        and keyword.value.value is True
        for keyword in call.keywords
    )


def _analyze_plan_ast(plan_text: str) -> list[_ASTFinding]:
    """Parse embedded code and flag structural risks that words alone cannot prove.

    Invalid Python is skipped honestly (no crash, no invented finding).
    """
    findings: list[_ASTFinding] = []
    for block in _extract_code_blocks(plan_text):
        try:
            tree = ast.parse(block)
        except SyntaxError:
            continue

        lock_names = {"Lock", "RLock", "Semaphore", "BoundedSemaphore"}
        names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        attrs = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
        has_lock = bool(names & lock_names) or bool(attrs & lock_names)

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                dotted = _dotted_name(node.func)
                short = dotted.rsplit(".", 1)[-1]
                line = getattr(node, "lineno", 0)
                if (
                    dotted in {"threading.Thread", "Thread", "ThreadPoolExecutor"}
                    or short in {"Thread", "ThreadPoolExecutor"}
                ) and not has_lock:
                    findings.append(
                        _ASTFinding(
                            RedTeamThreatCategory.CONCURRENCY,
                            f"AST:CONCURRENCY:{dotted or short} sem Lock no bloco (linha {line})",
                        )
                    )
                if dotted.startswith("subprocess.") and short in {
                    "run",
                    "call",
                    "check_call",
                    "check_output",
                    "Popen",
                }:
                    if not _has_kwarg(node, "timeout"):
                        findings.append(
                            _ASTFinding(
                                RedTeamThreatCategory.NETWORK_TIMEOUTS,
                                f"AST:NETWORK_TIMEOUTS:{dotted} sem timeout (linha {line})",
                            )
                        )
                    if _kwarg_is_true(node, "shell"):
                        findings.append(
                            _ASTFinding(
                                RedTeamThreatCategory.PRIVILEGE_MCP,
                                f"AST:PRIVILEGE_MCP:{dotted} com shell=True (linha {line})",
                            )
                        )
                if dotted.startswith(("requests.", "httpx.")) and not _has_kwarg(node, "timeout"):
                    findings.append(
                        _ASTFinding(
                            RedTeamThreatCategory.NETWORK_TIMEOUTS,
                            f"AST:NETWORK_TIMEOUTS:{dotted} sem timeout (linha {line})",
                        )
                    )
                if dotted in {"eval", "exec", "os.system"}:
                    findings.append(
                        _ASTFinding(
                            RedTeamThreatCategory.PRIVILEGE_MCP,
                            f"AST:PRIVILEGE_MCP:{dotted} executa entrada não confiável (linha {line})",
                        )
                    )
                if dotted in {"pickle.load", "pickle.loads"} or dotted == "yaml.load":
                    findings.append(
                        _ASTFinding(
                            RedTeamThreatCategory.DATA_INTEGRITY,
                            f"AST:DATA_INTEGRITY:{dotted} desserializa payload não confiável (linha {line})",
                        )
                    )
            elif isinstance(node, ast.ExceptHandler):
                silent = all(isinstance(stmt, ast.Pass) for stmt in node.body) or any(
                    isinstance(stmt, ast.Return) and stmt.value is None for stmt in node.body
                )
                broad = node.type is None or (
                    isinstance(node.type, ast.Name)
                    and node.type.id in {"Exception", "BaseException"}
                )
                if broad and silent:
                    findings.append(
                        _ASTFinding(
                            RedTeamThreatCategory.FAULT_TOLERANCE,
                            f"AST:FAULT_TOLERANCE: except silencioso (linha {node.lineno})",
                        )
                    )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                defaults = list(node.args.defaults) + [
                    default for default in node.args.kw_defaults if default is not None
                ]
                for default in defaults:
                    if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                        findings.append(
                            _ASTFinding(
                                RedTeamThreatCategory.DATA_INTEGRITY,
                                f"AST:DATA_INTEGRITY: default mutável em {node.name} (linha {default.lineno})",
                            )
                        )

    unique: dict[tuple[str, str], _ASTFinding] = {}
    for finding in findings:
        unique[(finding.category.value, finding.detail)] = finding
    return list(unique.values())


def _digest_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _evidence_digest(records: list[EvidenceRecord]) -> str:
    payload = json.dumps(
        [
            {"kind": record.kind.value, "source": record.source, "detail": record.detail}
            for record in records
        ],
        sort_keys=True,
        ensure_ascii=False,
    )
    return _digest_text(payload)


class ProbeRunner:
    """Execute structural evidence probes confined to the workspace (IMP-0066 / ADR-059)."""

    def __init__(self, workspace_root: str | Path = ".") -> None:
        self.workspace_root = Path(workspace_root).resolve()

    def run(self, probe: HardeningProbe) -> HardeningProbe:
        """Return the probe with an honest outcome (never GREEN on error)."""
        target = self._resolve(probe.probe_target)
        if target is None:
            return probe.model_copy(
                update={
                    "outcome": ProbeOutcome.ERROR,
                    "detail": "alvo ausente, não é arquivo ou está fora do workspace",
                }
            )
        try:
            source = target.read_text(encoding="utf-8", errors="ignore")
        except OSError as exc:
            return probe.model_copy(
                update={"outcome": ProbeOutcome.ERROR, "detail": f"OSError: {exc}"}
            )
        try:
            ast.parse(source)
        except SyntaxError as exc:
            return probe.model_copy(
                update={"outcome": ProbeOutcome.ERROR, "detail": f"SyntaxError: {exc}"}
            )
        try:
            category = RedTeamThreatCategory(probe.probe_rule)
        except ValueError:
            return probe.model_copy(
                update={
                    "outcome": ProbeOutcome.ERROR,
                    "detail": f"regra de probe desconhecida: {probe.probe_rule}",
                }
            )

        findings = _analyze_plan_ast(f"```python\n{source}\n```")
        hits = [finding.detail for finding in findings if finding.category == category]
        if hits:
            return probe.model_copy(
                update={"outcome": ProbeOutcome.RED, "detail": "; ".join(hits[:5])}
            )
        return probe.model_copy(
            update={"outcome": ProbeOutcome.GREEN, "detail": "nenhum sinal estrutural de risco"}
        )

    def run_many(self, probes: list[HardeningProbe]) -> list[HardeningProbe]:
        """Run a probe matrix sequentially and deterministically."""
        return [self.run(probe) for probe in probes]

    def _resolve(self, raw: str) -> Path | None:
        if not raw.strip():
            return None
        candidate = Path(raw)
        resolved = (
            candidate.resolve()
            if candidate.is_absolute()
            else (self.workspace_root / candidate).resolve()
        )
        try:
            resolved.relative_to(self.workspace_root)
        except ValueError:
            return None
        return resolved if resolved.is_file() else None


def _validate_hardening(
    hardening: TranscendenceHardening,
    valid_invariants: list[str],
    expected_category: RedTeamThreatCategory | None = None,
    independent_evidence: dict[RedTeamThreatCategory, list[str]] | None = None,
) -> list[str]:
    """Audit a single TranscendenceHardening for substance, invariants, and category controls."""
    checks = (
        ("estratégia de transcendência", hardening.transcendence_strategy),
        ("invariante formal", hardening.formal_invariant),
        ("mecanismo de resiliência", hardening.resilience_mechanism),
    )
    reasons = [
        f"{label} ausente ou placeholder" for label, val in checks if _is_placeholder_or_empty(val)
    ]
    if not _is_invariant_reflected(hardening.formal_invariant, valid_invariants):
        reasons.append("invariante formal não refletida em structural_invariants")

    probe = hardening.probe
    if probe is not None and probe.outcome != ProbeOutcome.SKIPPED:
        # IMP-0066 / ADR-059: the probe is the oracle; RED is pending evidence
        # for the implementation phase, ERROR is never certification.
        if probe.outcome not in (ProbeOutcome.RED, ProbeOutcome.GREEN):
            reasons.append(f"probe {probe.outcome.value}: {probe.detail}")
        return reasons

    cat = expected_category or _infer_category_from_text(hardening.original_weakness)
    if cat is not None:
        if hardening.template_generated:
            # IMP-0060 / ADR-055: a template proposal cannot certify itself using the
            # very vocabulary the oracle searches. Only independent evidence counts.
            external = " ".join((independent_evidence or {}).get(cat, []))
            if not external:
                reasons.append(
                    f"hardening gerado por template sem evidência independente para {cat.value}"
                )
            elif not _has_mitigation_signal(external, cat):
                reasons.append(
                    f"evidência independente não comprova controle para categoria {cat.value}"
                )
        else:
            combined = f"{hardening.transcendence_strategy} {hardening.formal_invariant} {hardening.resilience_mechanism}"
            if not _has_mitigation_signal(combined, cat):
                reasons.append(f"controles arquiteturais insuficientes para categoria {cat.value}")
    return reasons


class AdversarialRedTeam:
    """Phase 1.5 and Phase 1.7: Attacks plans and re-verifies transcended architectures.

    IMP-0054 / ADR-046: every threat axis always receives a finite verdict
    (VULNERABLE / MITIGATED / NON_APPLICABLE / UNKNOWN) and confidence is derived
    from axis coverage — the historical fixed ``0.98`` self-certification is gone.
    """

    # Defaults at class level keep subclasses that bypass __init__() (test doubles,
    # injected collaborators) working without the Wave 2 semantic-judge attributes.
    router: Any | None = None
    enable_semantic_judge: bool = True
    judge_engine: Any | None = None

    def __init__(
        self,
        router: Any | None = None,
        enable_semantic_judge: bool | None = None,
        judge_engine: Any | None = None,
    ) -> None:
        self.router = router
        self.judge_engine = judge_engine
        # IMP-0060 / ADR-055: the judge is on by default; absence of an engine is
        # an explicit, observable fallback instead of a silent heuristic-only run.
        self.enable_semantic_judge = (
            True if enable_semantic_judge is None else enable_semantic_judge
        )
        self._lock = threading.RLock()
        self._judge_fallback_emitted = False

    _fallback_lock: threading.RLock = threading.RLock()

    def _emit_judge_fallback(self, reason: str) -> None:
        """Emit at most one structured fallback event per engine instance."""
        with self._fallback_lock:
            if getattr(self, "_judge_fallback_emitted", False):
                return
            self._judge_fallback_emitted = True
        emit_fallback_event(
            component="adversarial.semantic_judge",
            primary="onnx-nli",
            fallback="heuristic-pattern-matcher",
            reason=reason,
        )

    @staticmethod
    def _rule_for_category(category: RedTeamThreatCategory) -> dict[str, Any] | None:
        """Return the heuristic threat rule for a mandatory axis, if defined."""
        for rule in _THREAT_RULES:
            if rule["category"] == category:
                return rule
        return None

    def _judge_axis(
        self, plan_text: str, rule: dict[str, Any], combined_text: str
    ) -> tuple[str, list[str]]:
        """Decide VULNERABLE vs MITIGATED for a matched axis; return (verdict, sources)."""
        sources: list[str] = []
        if self.judge_engine is not None:
            try:
                judgment = self.judge_engine.decide_noul(
                    state=f"CATEGORIA: {rule['category'].value}\nPLANO:\n{plan_text[:1200]}",
                    hypothesis=(
                        f"A vulnerabilidade '{rule['title']}' ({rule['category'].value}) "
                        "permanece sem mitigação real no plano."
                    ),
                    instructions="Avalie se o texto descreve risco real não mitigado (True) ou controle já aplicado (False).",
                )
                if not judgment.decision and judgment.probability >= 0.7:
                    return "MITIGATED", [f"judge_engine={judgment.engine_name}"]
            except (RuntimeError, ValueError, TypeError, OSError, AttributeError) as exc:
                logger.debug("Independent judge fallback to VULNERABLE: %s", exc)
            return "VULNERABLE", sources
        if self.enable_semantic_judge:
            if self.router is not None:
                try:
                    judge = self.router.judge_red_team_finding(
                        plan_text=plan_text,
                        category=rule["category"].value,
                        title=rule["title"],
                    )
                    if not judge.decision:
                        return "MITIGATED", [f"router_judge={judge.engine_name}"]
                except (RuntimeError, ValueError, TypeError, OSError, AttributeError) as exc:
                    logger.debug("Semantic Red Team judge fallback: %s", exc)
                    self._emit_judge_fallback(f"judge error: {exc}")
            else:
                self._emit_judge_fallback(
                    "semantic judge enabled by default but no router/judge_engine was injected"
                )
        return "VULNERABLE", sources

    def attack(
        self,
        plan_id: str,
        plan_text: str,
        context: dict[str, Any] | None = None,
        evidence: dict[str, str] | None = None,
    ) -> RedTeamAttackReport:
        """Execute Phase 1.5 adversarial attack with mandatory per-axis verdicts."""
        vulnerabilities: list[RedTeamVulnerability] = []
        combined_text = plan_text.lower() + (f" {str(context).lower()}" if context else "")
        evidence = evidence or {}
        axes_report: dict[str, str] = {}
        axes_unknown: list[str] = []
        evidence_sources: list[str] = []
        evidence_chain: list[EvidenceRecord] = []
        ast_findings = _analyze_plan_ast(plan_text)
        ast_by_category: dict[RedTeamThreatCategory, list[str]] = {}
        for finding in ast_findings:
            ast_by_category.setdefault(finding.category, []).append(finding.detail)

        for category in RedTeamThreatCategory:
            rule = self._rule_for_category(category)
            ast_hits = ast_by_category.get(category, [])
            if ast_hits and rule is not None:
                # Structural evidence is a hard oracle: never downgraded by an NLI judge.
                vulnerabilities.append(
                    RedTeamVulnerability(
                        id=f"VULN-{len(vulnerabilities) + 1:03d}",
                        category=rule["category"],
                        severity=rule["severity"],
                        title=rule["title"],
                        description="; ".join(ast_hits),
                        attack_vector=rule["attack_vector"],
                        target_component=rule["target_component"],
                        evidence_kind=AdversarialEvidenceKind.AST_STRUCTURAL,
                        evidence_detail="; ".join(ast_hits),
                    )
                )
                evidence_sources.append(f"{category.value}: AST structural evidence")
                evidence_detail = "; ".join(ast_hits)
                evidence_chain.append(
                    EvidenceRecord(
                        kind=EvidenceRecordKind.AST,
                        source=f"attack:{category.value}",
                        detail=evidence_detail,
                        digest=_digest_text(evidence_detail),
                    )
                )
                axes_report[category.value] = "VULNERABLE"
                continue

            matched = rule is not None and any(
                re.search(pattern, combined_text) for pattern in _patterns_for(rule)
            )
            if matched and rule is not None:
                verdict, judge_sources = self._judge_axis(plan_text, rule, combined_text)
                evidence_sources.extend(judge_sources)
                if verdict == "VULNERABLE":
                    vulnerabilities.append(
                        RedTeamVulnerability(
                            id=f"VULN-{len(vulnerabilities) + 1:03d}",
                            category=rule["category"],
                            severity=rule["severity"],
                            title=rule["title"],
                            description=rule["description"],
                            attack_vector=rule["attack_vector"],
                            target_component=rule["target_component"],
                        )
                    )
                    evidence_chain.append(
                        EvidenceRecord(
                            kind=EvidenceRecordKind.HEURISTIC,
                            source=f"attack:{category.value}",
                            detail=rule["title"],
                            digest=_digest_text(rule["title"]),
                        )
                    )
                axes_report[category.value] = verdict
                continue

            justification = evidence.get(category.value)
            if justification:
                axes_report[category.value] = "NON_APPLICABLE"
                evidence_sources.append(f"{category.value}: {justification}")
                evidence_chain.append(
                    EvidenceRecord(
                        kind=EvidenceRecordKind.GIT,
                        source=f"evidence:{category.value}",
                        detail=justification,
                        digest=_digest_text(justification),
                    )
                )
            else:
                axes_report[category.value] = "UNKNOWN"
                axes_unknown.append(category.value)

        axes_unknown = sorted(axes_unknown)
        highest = _compute_highest_severity(vulnerabilities)
        is_blocked = _is_blocking_severity(highest)
        definitive = sum(1 for verdict in axes_report.values() if verdict != "UNKNOWN")
        mode_tag = (
            "hybrid-fast-guard+nli"
            if self.judge_engine is not None
            or (self.enable_semantic_judge and self.router is not None)
            else "heuristic-pattern-matcher"
        )
        judge_note = (
            f" Juízes/Evidências: {'; '.join(evidence_sources)}." if evidence_sources else ""
        )
        narrative = (
            f"[analysis_mode={mode_tag}|coverage={definitive}/5] O Red Team identificou "
            f"{len(vulnerabilities)} vulnerabilidades conceituais no plano {plan_id}. "
            f"Severidade máxima: {highest.value}. "
            f"Bloqueio de avanço para implementação: {'SIM' if is_blocked else 'NÃO'}. "
            f"Eixos UNKNOWN (sem veredito definitivo): {len(axes_unknown)}.{judge_note}"
        )
        return RedTeamAttackReport(
            plan_id=plan_id,
            total_vulnerabilities=len(vulnerabilities),
            vulnerabilities=vulnerabilities,
            highest_severity=highest,
            attack_narrative=narrative,
            is_blocked=is_blocked,
            axes_report=axes_report,
            axes_unknown=axes_unknown,
            evidence_sources=evidence_sources,
            ast_findings=[finding.detail for finding in ast_findings],
            evidence_chain=evidence_chain,
        )

    def re_verify(
        self,
        transcendence_plan: TranscendencePlan,
        attack_report: RedTeamAttackReport | None = None,
        independent_evidence: dict[str, list[str]] | None = None,
    ) -> RedTeamAttackReport:
        """Execute Phase 1.7: Re-verify hardenings, invariants, residual risk, and architecture."""
        valid_invariants = [
            inv.strip()
            for inv in transcendence_plan.structural_invariants
            if not _is_placeholder_or_empty(inv)
        ]
        ctx = _ReVerifyContext(valid_invariants=valid_invariants)
        evidence_map = self._independent_evidence_map(attack_report, independent_evidence)

        self._check_residual_risk(transcendence_plan, ctx)
        if attack_report is not None:
            self._audit_attack_coverage(
                attack_report, transcendence_plan.hardenings, ctx, evidence_map
            )
        self._audit_remaining_hardenings(transcendence_plan.hardenings, ctx, evidence_map)
        self._scan_architecture_threats(transcendence_plan.transcended_architecture, ctx)

        highest = _compute_highest_severity(ctx.residual_vulns)
        is_blocked = _is_blocking_severity(highest)
        narrative = self._build_reverify_narrative(transcendence_plan, ctx, highest, is_blocked)

        # IMP-0054 / ADR-046: re-verification inherits the per-axis coverage decided in
        # Phase 1.5 — confidence is computed over the same axes it verified.
        inherited_axes = attack_report.axes_report if attack_report is not None else {}
        inherited_unknown = attack_report.axes_unknown if attack_report is not None else []
        inherited_sources = attack_report.evidence_sources if attack_report is not None else []

        return RedTeamAttackReport(
            plan_id=transcendence_plan.plan_id,
            total_vulnerabilities=len(ctx.residual_vulns),
            vulnerabilities=ctx.residual_vulns,
            highest_severity=highest,
            attack_narrative=narrative,
            is_blocked=is_blocked,
            axes_report=inherited_axes,
            axes_unknown=inherited_unknown,
            evidence_sources=inherited_sources,
        )

    @staticmethod
    def _independent_evidence_map(
        attack_report: RedTeamAttackReport | None,
        explicit: dict[str, list[str]] | None,
    ) -> dict[RedTeamThreatCategory, list[str]]:
        """Collect evidence that does not originate from the hardening proposal itself."""
        evidence: dict[RedTeamThreatCategory, list[str]] = {}
        if attack_report is not None:
            for vuln in attack_report.vulnerabilities:
                if (
                    vuln.evidence_kind == AdversarialEvidenceKind.AST_STRUCTURAL
                    and vuln.evidence_detail
                ):
                    evidence.setdefault(vuln.category, []).append(vuln.evidence_detail)
        for raw_category, items in (explicit or {}).items():
            try:
                category = RedTeamThreatCategory(raw_category)
            except ValueError:
                continue
            evidence.setdefault(category, []).extend(str(item) for item in items)
        return evidence

    @staticmethod
    def _check_residual_risk(plan: TranscendencePlan, ctx: _ReVerifyContext) -> None:
        risk_level = plan.residual_risk.strip().upper()
        if risk_level in ("LOW", "MEDIUM", "NONE"):
            return
        severity = (
            RedTeamVulnerabilitySeverity.CRITICAL
            if risk_level == "CRITICAL"
            else RedTeamVulnerabilitySeverity.HIGH
        )
        label = risk_level or "<VAZIO>"
        ctx.residual_vulns.append(
            RedTeamVulnerability(
                id=ctx.next_id("RESIDUAL-RISK"),
                category=RedTeamThreatCategory.FAULT_TOLERANCE,
                severity=severity,
                title=f"Risco Residual Não Aceitável ({label})",
                description=f"TranscendencePlan declarou residual_risk='{plan.residual_risk}', bloqueando Fase 1.7.",
                attack_vector="Risco residual elevado ou não reconhecido aceito sem blindagem.",
                target_component="transcendence_plan.residual_risk",
            )
        )

    @classmethod
    def _audit_attack_coverage(
        cls,
        attack_report: RedTeamAttackReport,
        hardenings: list[TranscendenceHardening],
        ctx: _ReVerifyContext,
        evidence_map: dict[RedTeamThreatCategory, list[str]] | None = None,
    ) -> None:
        hardenings_by_id: dict[str, list[TranscendenceHardening]] = {}
        for hardening in hardenings:
            hardenings_by_id.setdefault(hardening.vulnerability_id, []).append(hardening)
        for vuln in attack_report.vulnerabilities:
            matched = hardenings_by_id.get(vuln.id, [])
            if not matched:
                ctx.add_from_vuln(
                    vuln,
                    title=f"Vulnerabilidade Não Coberta: {vuln.title}",
                    description=f"{vuln.description} (Sem TranscendenceHardening cobrindo '{vuln.id}')",
                )
                continue
            cls._evaluate_matched_hardenings(vuln, matched, ctx, evidence_map)

    @staticmethod
    def _evaluate_matched_hardenings(
        vuln: RedTeamVulnerability,
        matched: list[TranscendenceHardening],
        ctx: _ReVerifyContext,
        evidence_map: dict[RedTeamThreatCategory, list[str]] | None = None,
    ) -> None:
        failure_reasons: list[str] = []
        for hardening in matched:
            ctx.checked_hardening_ids.add(id(hardening))
            failure_reasons.extend(
                _validate_hardening(
                    hardening,
                    ctx.valid_invariants,
                    vuln.category,
                    independent_evidence=evidence_map,
                )
            )
        if not failure_reasons:
            ctx.mitigated_categories.add(vuln.category)
            return
        eff_sev = (
            vuln.severity
            if _is_blocking_severity(vuln.severity)
            else RedTeamVulnerabilitySeverity.HIGH
        )
        ctx.add_from_vuln(
            vuln,
            title=f"Mitigação Insuficiente para {vuln.id}: {vuln.title}",
            description="; ".join(dict.fromkeys(failure_reasons)),
            severity=eff_sev,
        )

    @classmethod
    def _audit_remaining_hardenings(
        cls,
        hardenings: list[TranscendenceHardening],
        ctx: _ReVerifyContext,
        evidence_map: dict[RedTeamThreatCategory, list[str]] | None = None,
    ) -> None:
        for hardening in hardenings:
            if id(hardening) in ctx.checked_hardening_ids:
                continue
            reasons = _validate_hardening(
                hardening, ctx.valid_invariants, independent_evidence=evidence_map
            )
            inferred_cat = _infer_category_from_text(hardening.original_weakness)
            if reasons:
                ctx.residual_vulns.append(
                    RedTeamVulnerability(
                        id=ctx.next_id(hardening.vulnerability_id),
                        category=inferred_cat or RedTeamThreatCategory.FAULT_TOLERANCE,
                        severity=RedTeamVulnerabilitySeverity.HIGH,
                        title=f"Hardening Hollow ou Sem Invariante ({hardening.vulnerability_id or 'sem ID'})",
                        description="; ".join(dict.fromkeys(reasons)),
                        attack_vector="Defesa superficial ou placeholder sem invariante formal.",
                        target_component="transcendence_plan.hardenings",
                    )
                )
                continue
            cls._register_valid_hardening_signals(hardening, inferred_cat, ctx, evidence_map)

    @staticmethod
    def _register_valid_hardening_signals(
        hardening: TranscendenceHardening,
        inferred_cat: RedTeamThreatCategory | None,
        ctx: _ReVerifyContext,
        evidence_map: dict[RedTeamThreatCategory, list[str]] | None = None,
    ) -> None:
        probe = hardening.probe
        if probe is not None and probe.outcome in (ProbeOutcome.RED, ProbeOutcome.GREEN):
            try:
                ctx.mitigated_categories.add(RedTeamThreatCategory(probe.probe_rule))
            except ValueError:
                pass
        external = " ".join((evidence_map or {}).get(inferred_cat, [])) if inferred_cat else ""
        if inferred_cat is not None and (not hardening.template_generated or external):
            ctx.mitigated_categories.add(inferred_cat)
        if hardening.template_generated:
            # A template proposal can only register mitigation backed by independent evidence.
            for cat in RedTeamThreatCategory:
                if external and _has_mitigation_signal(external, cat):
                    ctx.mitigated_categories.add(cat)
            return
        combined = f"{hardening.transcendence_strategy} {hardening.formal_invariant} {hardening.resilience_mechanism}"
        for cat in RedTeamThreatCategory:
            if _has_mitigation_signal(combined, cat):
                ctx.mitigated_categories.add(cat)

    @staticmethod
    def _scan_architecture_threats(transcended_architecture: str, ctx: _ReVerifyContext) -> None:
        arch_lower = transcended_architecture.lower()
        if not arch_lower.strip():
            return
        flagged = {
            v.category
            for v in ctx.residual_vulns
            if v.target_component != "transcendence_plan.residual_risk"
        }
        for rule in _THREAT_RULES:
            rule_cat = rule["category"]
            if rule_cat in flagged:
                continue
            patterns = (
                [p for p in _patterns_for(rule) if p not in _BENIGN_TOPIC_PATTERNS]
                if rule_cat in ctx.mitigated_categories
                else _patterns_for(rule)
            )
            if any(re.search(pattern, arch_lower) for pattern in patterns):
                ctx.residual_vulns.append(
                    RedTeamVulnerability(
                        id=ctx.next_id(),
                        category=rule_cat,
                        severity=rule["severity"],
                        title=f"Ameaça Não Mitigada na Arquitetura Transcendida: {rule['title']}",
                        description=f"{rule['description']} (Detectado em transcended_architecture sem invariante)",
                        attack_vector=rule["attack_vector"],
                        target_component="transcendence_plan.transcended_architecture",
                    )
                )

    @staticmethod
    def _build_reverify_narrative(
        plan: TranscendencePlan,
        ctx: _ReVerifyContext,
        highest: RedTeamVulnerabilitySeverity,
        is_blocked: bool,
    ) -> str:
        prefix = (
            f"[analysis_mode=heuristic-pattern-matcher] "
            f"Re-verificação adversarial da Fase 1.7 para o plano {plan.plan_id}: "
        )
        stats = f"{len(plan.hardenings)} hardenings e {len(ctx.valid_invariants)} invariantes (residual_risk={plan.residual_risk})"
        if not ctx.residual_vulns:
            return f"{prefix}{stats} auditados com 0 falhas residuais. Selo concedido."
        ids = ", ".join(
            f"{v.id}({v.category.value}/{v.severity.value})" for v in ctx.residual_vulns
        )
        return (
            f"{prefix}{len(ctx.residual_vulns)} falhas residuais detectadas [{ids}] após "
            f"auditoria de {stats}. Severidade máxima: {highest.value}. "
            f"Bloqueio: {'SIM' if is_blocked else 'NÃO'}."
        )

    def generate_chaos_matrix(self, transcendence_plan: TranscendencePlan) -> list[ChaosTestCase]:
        """Synthesize mandatory Chaos Test cases for Shift-Left TDD based on hardenings."""
        chaos_cases = [
            ChaosTestCase(
                case_id=f"CHAOS-{i:03d}",
                vulnerability_id=h.vulnerability_id,
                name=f"Injeção de Caos: {h.transcendence_strategy}",
                category="CHAOS",
                injection_trigger=f"Injetar falha artificial simulando {h.original_weakness.lower()}",
                expected_behavior=(
                    f"Sistema contém falha via {h.resilience_mechanism} e preserva invariante: "
                    f"{h.formal_invariant}"
                ),
                tdd_scenario=f"test_chaos_{h.vulnerability_id.lower().replace('-', '_')}_{i}",
            )
            for i, h in enumerate(transcendence_plan.hardenings, start=1)
        ]
        if not chaos_cases:
            chaos_cases.append(
                ChaosTestCase(
                    case_id="CHAOS-001",
                    vulnerability_id="",
                    name="Injeção de Caos Baseline: Timeout e Cancelamento",
                    category="CHAOS",
                    injection_trigger="Simular interrupção abrupta de sinal (SIGINT/Timeout)",
                    expected_behavior="Garante que recursos abertos sejam encerrados limpos e sem vazamentos",
                    tdd_scenario="test_chaos_baseline_cancellation",
                )
            )
        return chaos_cases


class ArchitectureTranscender:
    """Phase 1.6: Transcends vulnerabilities into formal invariants and immune architectures."""

    def __init__(self, workspace_root: str | Path = ".") -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self._probe_runner = ProbeRunner(self.workspace_root)

    def transcend(
        self,
        plan_id: str,
        original_plan: str,
        attack_report: RedTeamAttackReport,
        target_files: list[str] | None = None,
    ) -> TranscendencePlan:
        """Synthesize dialectical transcendence plan resolving all detected flaws."""
        hardenings: list[TranscendenceHardening] = []
        structural_invariants: list[str] = []
        probe_target = target_files[0] if target_files else ""

        for vuln in attack_report.vulnerabilities:
            mapping = _TRANSCENDENCE_STRATEGIES.get(
                vuln.category,
                {
                    "strategy": "Defesa em Profundidade e Imutabilidade",
                    "invariant": "Todo dado externo deve ser validado estritamente em fronteiras de sistema.",
                    "mechanism": "Contratos Pydantic v2 e isolamento de escopo.",
                },
            )

            probe = HardeningProbe(
                vulnerability_id=vuln.id,
                probe_rule=vuln.category.value,
                probe_target=probe_target,
            )
            if probe_target:
                runner = getattr(self, "_probe_runner", None) or ProbeRunner()
                probe = runner.run(probe)

            hardenings.append(
                TranscendenceHardening(
                    vulnerability_id=vuln.id,
                    original_weakness=vuln.title,
                    transcendence_strategy=mapping["strategy"],
                    formal_invariant=mapping["invariant"],
                    resilience_mechanism=mapping["mechanism"],
                    template_generated=True,
                    probe=probe,
                )
            )
            structural_invariants.append(mapping["invariant"])

        dedup_invariants = list(dict.fromkeys(structural_invariants))
        return TranscendencePlan(
            plan_id=plan_id,
            hardenings=hardenings,
            transcended_architecture=self._build_arch_summary(
                plan_id, hardenings, dedup_invariants
            ),
            structural_invariants=dedup_invariants,
            residual_risk="LOW",
        )

    @staticmethod
    def _build_arch_summary(
        plan_id: str, hardenings: list[TranscendenceHardening], dedup_invariants: list[str]
    ) -> str:
        """Build an accurate architectural summary matching active hardenings or baseline."""
        if not hardenings:
            return (
                f"Arquitetura Baseline Verificada para {plan_id}:\n"
                f"- Invariantes Formais Ativas: 0 (nenhuma vulnerabilidade detectada na Fase 1.5).\n"
                f"- Postura de Resiliência: Execução determinística com contratos Pydantic v2 preservados."
            )
        mechanisms = "; ".join(dict.fromkeys(h.resilience_mechanism for h in hardenings))
        strategies = "; ".join(dict.fromkeys(h.transcendence_strategy for h in hardenings))
        return (
            f"Arquitetura Proposta para {plan_id}:\n"
            f"- Invariantes Propostas: {len(dedup_invariants)}\n"
            f"- Hardenings propostos: {len(hardenings)} (pendentes de evidência independente)\n"
            f"- Estratégias: {strategies}\n"
            f"- Mecanismos: {mechanisms}"
        )


class AdversarialLoopCoordinator:
    """Master Coordinator for Tri-Phase Adversarial Loop (1.5 -> 1.6 -> 1.7)."""

    def __init__(
        self,
        red_team: AdversarialRedTeam | None = None,
        transcender: ArchitectureTranscender | None = None,
    ) -> None:
        self.red_team = red_team or AdversarialRedTeam()
        self.transcender = transcender or ArchitectureTranscender()

    def run_dialectical_loop(
        self,
        plan_id: str,
        plan_text: str,
        context: dict[str, Any] | None = None,
        risk_level: str = "MEDIUM",
        force_attack: bool = False,
        evidence: dict[str, str] | None = None,
        independent_evidence: dict[str, list[str]] | None = None,
        target_files: list[str] | None = None,
    ) -> DialecticalLoopResult:
        """Run the full 3-phase dialectical loop or evaluate fast-path bypass.

        IMP-0054 / ADR-046: ``confidence_score`` is derived from the per-axis
        coverage of the final re-verification (0.2 per definitive axis) — the
        historical hardcoded ``0.98`` self-certification is gone.
        """
        start_time = time.perf_counter()

        # Fast-Path Bypass evaluation
        if not force_attack and self._is_bypass_eligible(plan_text, risk_level):
            return self._build_bypass_result(plan_id, start_time)

        # Phase 1.5: Adversarial Red Team Attack
        attack_report = self.red_team.attack(
            plan_id=plan_id, plan_text=plan_text, context=context, evidence=evidence
        )
        transcendence_plan, re_attack, iterations_completed = self._run_hardening_rounds(
            plan_id, plan_text, attack_report, independent_evidence, target_files
        )

        definitive_axes = sum(
            1 for verdict in re_attack.axes_report.values() if verdict != "UNKNOWN"
        )
        coverage_ratio = round(0.2 * definitive_axes, 2)
        if definitive_axes == 0:
            # IMP-0060 / ADR-055: zero definitive axes is zero evidence, never a seal.
            status = RedTeamVerdictStatus.INSUFFICIENT_EVIDENCE
        elif re_attack.is_blocked or coverage_ratio < 0.4:
            status = RedTeamVerdictStatus.HARDEN_REQUIRED
        else:
            status = RedTeamVerdictStatus.VERIFIED
        if status == RedTeamVerdictStatus.VERIFIED and coverage_ratio < 0.6:
            re_attack = re_attack.model_copy(
                update={
                    "attack_narrative": (
                        f"{re_attack.attack_narrative} "
                        "[LIMITED COVERAGE: cobertura de eixos "
                        f"{definitive_axes}/5 — evidência parcial, revisar antes do merge.]"
                    )
                }
            )
        verdict = AdversarialVerdict(
            status=status,
            iterations_completed=iterations_completed,
            unresolved_vulnerabilities=[v.id for v in re_attack.vulnerabilities],
            chaos_matrix=self.red_team.generate_chaos_matrix(transcendence_plan),
            confidence_score=coverage_ratio,
            evidence_digest=_evidence_digest(
                [*attack_report.evidence_chain, *re_attack.evidence_chain]
            ),
        )
        return DialecticalLoopResult(
            plan_id=plan_id,
            initial_attack=attack_report,
            transcendence=transcendence_plan,
            re_verification=re_attack,
            verdict=verdict,
            duration_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
        )

    def _transcend(
        self,
        plan_id: str,
        plan_text: str,
        attack_report: RedTeamAttackReport,
        target_files: list[str] | None,
    ) -> TranscendencePlan:
        """Call the transcender with target files only when its contract supports it."""
        parameters = inspect.signature(self.transcender.transcend).parameters
        if target_files and "target_files" in parameters:
            return self.transcender.transcend(
                plan_id, plan_text, attack_report, target_files=target_files
            )
        return self.transcender.transcend(plan_id, plan_text, attack_report)

    def _run_hardening_rounds(
        self,
        plan_id: str,
        plan_text: str,
        attack_report: RedTeamAttackReport,
        independent_evidence: dict[str, list[str]] | None = None,
        target_files: list[str] | None = None,
    ) -> tuple[TranscendencePlan, RedTeamAttackReport, int]:
        """Run bounded iterative hardening (1.6 -> 1.7) up to _MAX_DIALECTICAL_ROUNDS.

        A round is only repeated when the evidence digest actually changed: without
        new evidence the second round is deterministically identical (IMP-0066).
        """
        current_attack = attack_report
        transcendence_plan: TranscendencePlan | None = None
        re_attack: RedTeamAttackReport | None = None
        iterations_completed = 0
        previous_digest = _evidence_digest(current_attack.evidence_chain)

        for iteration in range(1, _MAX_DIALECTICAL_ROUNDS + 1):
            iterations_completed = iteration
            transcendence_plan = self._transcend(plan_id, plan_text, current_attack, target_files)
            re_attack = self.red_team.re_verify(
                transcendence_plan,
                attack_report=current_attack,
                independent_evidence=independent_evidence,
            )
            if not re_attack.is_blocked:
                break
            if iteration < _MAX_DIALECTICAL_ROUNDS:
                refined = self._build_refinement_report(attack_report, re_attack)
                refined_digest = _evidence_digest(refined.evidence_chain)
                if refined_digest == previous_digest:
                    break
                current_attack = refined
                previous_digest = refined_digest

        if transcendence_plan is None or re_attack is None:
            raise RuntimeError("Dialectical loop executed zero iterations unexpectedly.")
        return transcendence_plan, re_attack, iterations_completed

    @staticmethod
    def _build_bypass_result(plan_id: str, start_time: float) -> DialecticalLoopResult:
        """Construct fast-path bypass result when low-risk heuristics qualify."""
        return DialecticalLoopResult(
            plan_id=plan_id,
            initial_attack=RedTeamAttackReport(
                plan_id=plan_id,
                attack_narrative=(
                    "[analysis_mode=heuristic-pattern-matcher] "
                    "Fast-Path Bypass: Nenhuma vulnerabilidade avaliada."
                ),
            ),
            verdict=AdversarialVerdict(
                status=RedTeamVerdictStatus.BYPASSED,
                iterations_completed=0,
                bypassed=True,
                bypass_reason=(
                    "[analysis_mode=heuristic-pattern-matcher] "
                    "Operação rotineira de baixo risco (Fast-Path Bypass ativado)"
                ),
                confidence_score=1.0,
            ),
            duration_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
        )

    @staticmethod
    def _build_refinement_report(
        initial_attack: RedTeamAttackReport, re_attack: RedTeamAttackReport
    ) -> RedTeamAttackReport:
        """Merge initial vulnerabilities with residual flaws to guide round-2 hardening."""
        merged: list[RedTeamVulnerability] = list(initial_attack.vulnerabilities)
        known_ids = {v.id for v in merged}
        for vuln in re_attack.vulnerabilities:
            if vuln.id not in known_ids:
                merged.append(vuln)
                known_ids.add(vuln.id)
        highest = _compute_highest_severity(merged)
        return RedTeamAttackReport(
            plan_id=initial_attack.plan_id,
            total_vulnerabilities=len(merged),
            vulnerabilities=merged,
            highest_severity=highest,
            attack_narrative=f"Refinamento dialético (Rodada 2): {re_attack.attack_narrative}",
            is_blocked=_is_blocking_severity(highest),
            axes_report=re_attack.axes_report or initial_attack.axes_report,
            axes_unknown=re_attack.axes_unknown or initial_attack.axes_unknown,
            evidence_sources=re_attack.evidence_sources or initial_attack.evidence_sources,
            evidence_chain=[
                *initial_attack.evidence_chain,
                *re_attack.evidence_chain,
            ],
        )

    def _is_bypass_eligible(self, plan_text: str, risk_level: str) -> bool:
        """Determine if a prompt or task qualifies for fast-path bypass."""
        if risk_level == "LOW":
            return True
        text_lower = plan_text.strip().lower()
        return text_lower.startswith(("pytest", "git status", "ruff", "mypy"))


def collect_git_evidence(workspace_root: str | Path) -> dict[str, str]:
    """Collect objective git evidence justifying NON_APPLICABLE axes (IMP-0054 / ADR-046).

    An axis is only justified as NON_APPLICABLE when the working tree proves it is out
    of scope (e.g. no MCP module touched); touched-scope axes stay absent so the attack
    keeps them UNKNOWN (honest uncertainty) instead of self-certified safety.
    """
    root = Path(workspace_root).resolve()
    evidence: dict[str, str] = {"provenance": "git status --porcelain"}
    files: list[str] = []
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode == 0:
            files = [line[3:].strip() for line in proc.stdout.splitlines() if len(line) > 3]
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("Git evidence collection failed: %s", exc)
        evidence["provenance"] = f"git status failed: {type(exc).__name__}"

    if not files:
        for category in RedTeamThreatCategory:
            evidence[category.value] = (
                "Nenhum arquivo modificado no working tree; eixo fora do escopo do diff."
            )
        return evidence

    scope_note = f"({len(files)} arquivos tocados)"
    if not any("mcp" in name.lower() for name in files):
        evidence["PRIVILEGE_MCP"] = f"Nenhum módulo MCP tocado pelo diff {scope_note}."
    if not any(
        re.search(r"(thread|async|concurrent|worker|pool)", name, re.IGNORECASE) for name in files
    ):
        evidence["CONCURRENCY"] = (
            f"Nenhum arquivo de concorrência (threading/async/worker) tocado {scope_note}."
        )
    if not any(
        re.search(r"(client|http|socket|subprocess|timeout|sse)", name, re.IGNORECASE)
        for name in files
    ):
        evidence["NETWORK_TIMEOUTS"] = (
            f"Nenhuma superfície de rede/subprocesso tocada {scope_note}."
        )
    if not any(
        re.search(r"(storage|cache|persist|database|repo|dataset|jsonl)", name, re.IGNORECASE)
        for name in files
    ):
        evidence["DATA_INTEGRITY"] = (
            f"Nenhuma superfície de persistência/dados tocada {scope_note}."
        )
    evidence["provenance"] = f"git status --porcelain {scope_note}: {'; '.join(files[:20])}"
    return evidence


class ChaosMatrixExecutor:
    """Execute ChaosTestCase probes honestly (IMP-0060 / ADR-055).

    Descriptive cases are never reported as executed. AST assertions are
    read-only and path-confined; pytest nodes run in a bounded subprocess.
    """

    def __init__(self, workspace_root: str | Path = ".", timeout_seconds: float = 60.0) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.timeout_seconds = timeout_seconds

    def execute(self, case: ChaosTestCase) -> ChaosExecutionResult:
        """Run one case, returning the honest outcome (never a fake PASS)."""
        started = time.perf_counter()
        if not case.executable or case.probe_kind == ChaosProbeKind.DESCRIPTIVE:
            return self._result(
                case,
                ChaosExecutionStatus.SKIPPED_DESCRIPTIVE,
                started,
                "Caso descritivo: nenhum probe executável foi fornecido.",
            )
        if case.probe_kind == ChaosProbeKind.AST_ASSERTION:
            return self._run_ast_assertion(case, started)
        if case.probe_kind == ChaosProbeKind.PYTEST_NODE:
            return self._run_pytest_node(case, started)
        return self._result(
            case,
            ChaosExecutionStatus.SKIPPED_DESCRIPTIVE,
            started,
            f"probe_kind não suportado: {case.probe_kind}",
        )

    def execute_matrix(self, cases: list[ChaosTestCase]) -> list[ChaosExecutionResult]:
        """Execute a whole Chaos Matrix sequentially and deterministically."""
        return [self.execute(case) for case in cases]

    @staticmethod
    def _result(
        case: ChaosTestCase,
        status: ChaosExecutionStatus,
        started: float,
        detail: str,
        evidence: dict[str, Any] | None = None,
    ) -> ChaosExecutionResult:
        return ChaosExecutionResult(
            case_id=case.case_id,
            status=status,
            duration_ms=round((time.perf_counter() - started) * 1000.0, 3),
            detail=detail,
            evidence=evidence or {},
        )

    def _resolve_target(self, raw_path: str) -> Path | None:
        candidate = Path(raw_path)
        resolved = (
            candidate.resolve()
            if candidate.is_absolute()
            else (self.workspace_root / candidate).resolve()
        )
        try:
            resolved.relative_to(self.workspace_root)
        except ValueError:
            return None
        return resolved

    def _run_ast_assertion(self, case: ChaosTestCase, started: float) -> ChaosExecutionResult:
        raw_path, _, symbol = case.probe_target.partition("::")
        if not raw_path.strip() or not symbol.strip():
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                "probe_target deve ser '<path>::<symbol>'.",
            )
        target = self._resolve_target(raw_path.strip())
        if target is None:
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                f"Caminho fora do workspace: {raw_path}",
            )
        if not target.is_file():
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                f"Arquivo inexistente: {raw_path}",
            )
        try:
            tree = ast.parse(target.read_text(encoding="utf-8", errors="replace"))
        except (OSError, SyntaxError) as exc:
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                f"Falha ao analisar {raw_path}: {type(exc).__name__}: {exc}",
            )

        defined: set[str] = set()
        referenced: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defined.add(node.name)
            elif isinstance(node, ast.Name):
                referenced.add(node.id)
            elif isinstance(node, ast.alias):
                defined.add(node.asname or node.name.rsplit(".", 1)[-1])
            elif isinstance(node, ast.Attribute):
                defined.add(node.attr)

        found = symbol.strip() in defined or symbol.strip() in referenced
        return self._result(
            case,
            ChaosExecutionStatus.EXECUTED_PASS if found else ChaosExecutionStatus.EXECUTED_FAIL,
            started,
            f"Símbolo '{symbol}' {'encontrado' if found else 'ausente'} em {raw_path}.",
            {"symbol": symbol, "file": str(target)},
        )

    def _run_pytest_node(self, case: ChaosTestCase, started: float) -> ChaosExecutionResult:
        node_id = case.probe_target.strip()
        if not node_id:
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                "probe_target vazio: esperado node id do pytest.",
            )
        try:
            completed = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", node_id],
                cwd=str(self.workspace_root),
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return self._result(
                case,
                ChaosExecutionStatus.TIMEOUT,
                started,
                f"pytest excedeu {self.timeout_seconds}s e foi encerrado.",
            )
        except OSError as exc:
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                f"Falha ao iniciar pytest: {type(exc).__name__}: {exc}",
            )
        output_tail = f"{completed.stdout or ''}{completed.stderr or ''}"[-500:]
        return self._result(
            case,
            ChaosExecutionStatus.EXECUTED_PASS
            if completed.returncode == 0
            else ChaosExecutionStatus.EXECUTED_FAIL,
            started,
            f"pytest rc={completed.returncode} para {node_id}.",
            {"returncode": completed.returncode, "output_tail": output_tail},
        )
