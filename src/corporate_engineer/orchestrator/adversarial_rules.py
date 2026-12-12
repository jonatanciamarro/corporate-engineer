"""Rules of the adversarial pipeline (IMP-0073 / ADR-061).

Extracted from ``corporate_engineer.orchestrator.adversarial`` which keeps the
historical import surface as a re-export facade.
"""

from __future__ import annotations

import ast
import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from corporate_engineer.models.adversarial import (
    EvidenceRecord,
    HardeningProbe,
    ProbeOutcome,
    RedTeamThreatCategory,
    RedTeamVulnerability,
    RedTeamVulnerabilitySeverity,
    TranscendenceHardening,
)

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
