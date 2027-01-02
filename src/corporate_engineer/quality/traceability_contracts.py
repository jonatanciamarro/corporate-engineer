"""Traceability contract checks (spec/threat/glossary) ? IMP-0125/0128/0129.

Extracted from contract_enforcer to respect structural budget (ADR-061).
"""

from __future__ import annotations

import re
from pathlib import Path

from corporate_engineer.models import ContractSeverity, ContractViolation

_REQ_ID_RE = re.compile(r"REQ-IMP-\d{4}-\d{2}")
_THR_ID_RE = re.compile(r"THR-IMP-\d{4}-\d{2}")
_SPEC_SECRET_RES = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]
_ABS_PATH_RE = re.compile(r"(?:[A-Za-z]:\\[^\s`\"']+|/(?:Users|home)/[^\s`\"']+)")


def iter_spec_files(specs_root: Path) -> list[Path]:
    if not specs_root.is_dir():
        return []
    return sorted(p for p in specs_root.rglob("*.md") if p.is_file())


def scan_spec_safety(
    spec_file: Path, text: str, *, contract_id: str = "spec-traceability"
) -> list[ContractViolation]:
    violations: list[ContractViolation] = []
    rel = spec_file.as_posix()
    for pattern in _SPEC_SECRET_RES:
        if pattern.search(text):
            violations.append(
                ContractViolation(
                    contract_id=contract_id,
                    severity=ContractSeverity.BLOCK,
                    detail=f"Segredo detectado na spec: {rel}.",
                    remediation="Remova credenciais/segredos da spec versionada.",
                )
            )
            break
    abs_match = _ABS_PATH_RE.search(text)
    if abs_match:
        violations.append(
            ContractViolation(
                contract_id=contract_id,
                severity=ContractSeverity.BLOCK,
                detail=f"Caminho absoluto local na spec {rel}: {abs_match.group(0)}.",
                remediation="Use caminhos relativos ao workspace na spec (calibrado IMP-0127).",
            )
        )
    return violations


def check_spec_traceability(workspace_root: Path) -> list[ContractViolation]:  # noqa: C901, PLR0912
    specs_root = workspace_root / "docs" / "specs"
    spec_files = iter_spec_files(specs_root)
    if not spec_files:
        return []
    violations: list[ContractViolation] = []
    defined: dict[str, str] = {}
    for spec_file in spec_files:
        text = spec_file.read_text(encoding="utf-8", errors="ignore")
        violations.extend(scan_spec_safety(spec_file, text))
        if spec_file.name != "requirements.md":
            continue
        seen_in_file: set[str] = set()
        for req_id in _REQ_ID_RE.findall(text):
            rel = spec_file.relative_to(workspace_root).as_posix()
            if req_id in seen_in_file:
                violations.append(
                    ContractViolation(
                        contract_id="spec-traceability",
                        severity=ContractSeverity.BLOCK,
                        detail=f"ID de requisito duplicado {req_id} em {rel}.",
                        remediation="Mantenha IDs REQ-IMP-XXXX-NN ?nicos por spec (calibrado IMP-0127).",
                    )
                )
            else:
                seen_in_file.add(req_id)
                defined.setdefault(req_id, rel)
    tests_root = workspace_root / "tests"
    cited: set[str] = set()
    if tests_root.is_dir():
        for test_file in sorted(tests_root.rglob("*.py")):
            if not test_file.is_file():
                continue
            try:
                text = test_file.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            cited.update(_REQ_ID_RE.findall(text))
    for req_id, rel in sorted(defined.items()):
        if req_id not in cited:
            violations.append(
                ContractViolation(
                    contract_id="spec-traceability",
                    severity=ContractSeverity.BLOCK,
                    detail=f"Requisito sem teste citado: {req_id} ({rel}).",
                    remediation="Cite o ID REQ no nome/docstring de um teste ou remova o requisito (calibrado IMP-0127).",
                )
            )
    for req_id in sorted(cited - set(defined)):
        violations.append(
            ContractViolation(
                contract_id="spec-traceability",
                severity=ContractSeverity.BLOCK,
                detail=f"Teste cita requisito inexistente na spec: {req_id}.",
                remediation="Defina o ID em docs/specs/IMP-XXXX/requirements.md ou remova a cita??o (calibrado IMP-0127).",
            )
        )
    return violations


def check_threat_traceability(workspace_root: Path) -> list[ContractViolation]:  # noqa: C901, PLR0912
    specs_root = workspace_root / "docs" / "specs"
    if not specs_root.is_dir():
        return []
    threat_files = sorted(p for p in specs_root.glob("*/threats.md") if p.is_file())
    if not threat_files:
        return []
    violations: list[ContractViolation] = []
    defined: dict[str, str] = {}
    for threat_file in threat_files:
        text = threat_file.read_text(encoding="utf-8", errors="ignore")
        violations.extend(scan_spec_safety(threat_file, text, contract_id="threat-traceability"))
        seen_in_file: set[str] = set()
        for thr_id in _THR_ID_RE.findall(text):
            rel = threat_file.relative_to(workspace_root).as_posix()
            if thr_id in seen_in_file:
                violations.append(
                    ContractViolation(
                        contract_id="threat-traceability",
                        severity=ContractSeverity.BLOCK,
                        detail=f"ID de amea?a duplicado {thr_id} em {rel}.",
                        remediation="Mantenha IDs THR-IMP-XXXX-NN ?nicos por spec (calibrado ratchet 2026-12-27).",
                    )
                )
            else:
                seen_in_file.add(thr_id)
                defined.setdefault(thr_id, rel)
    tests_root = workspace_root / "tests"
    cited: set[str] = set()
    if tests_root.is_dir():
        for test_file in sorted(tests_root.rglob("*.py")):
            if not test_file.is_file():
                continue
            try:
                text = test_file.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            cited.update(_THR_ID_RE.findall(text))
    for thr_id, rel in sorted(defined.items()):
        if thr_id not in cited:
            violations.append(
                ContractViolation(
                    contract_id="threat-traceability",
                    severity=ContractSeverity.BLOCK,
                    detail=f"Amea?a STRIDE sem teste de abuso citado: {thr_id} ({rel}).",
                    remediation="Cite o ID THR em um teste de abuso/seguran?a ou remova a amea?a (calibrado ratchet 2026-12-27).",
                )
            )
    for thr_id in sorted(cited - set(defined)):
        violations.append(
            ContractViolation(
                contract_id="threat-traceability",
                severity=ContractSeverity.BLOCK,
                detail=f"Teste cita amea?a inexistente na spec: {thr_id}.",
                remediation="Defina o ID em docs/specs/IMP-XXXX/threats.md ou remova a cita??o (calibrado ratchet 2026-12-27).",
            )
        )
    return violations


def check_glossary_drift(workspace_root: Path) -> list[ContractViolation]:
    glossary = workspace_root / "docs" / "standards" / "glossary-ubiquitous-language.md"
    violations: list[ContractViolation] = []
    if not glossary.is_file():
        return [
            ContractViolation(
                contract_id="glossary-drift",
                severity=ContractSeverity.WARN,
                detail="Gloss?rio ub?quo ausente (docs/standards/glossary-ubiquitous-language.md).",
                remediation="Crie o gloss?rio can?nico (IMP-0129) com os 10 dom?nios e fronteiras MCP/CLI.",
            )
        ]
    text = glossary.read_text(encoding="utf-8", errors="ignore")
    required_domains = [
        "Base",
        "Orchestration",
        "Adversarial",
        "Quality",
        "SystemOne",
        "MCP",
        "Eval",
        "LoRA",
        "Telemetry",
        "RAG",
    ]
    for domain in required_domains:
        if domain not in text:
            violations.append(
                ContractViolation(
                    contract_id="glossary-drift",
                    severity=ContractSeverity.WARN,
                    detail=f"Dom?nio can?nico ausente no gloss?rio: {domain}.",
                    remediation="Adicione o termo can?nico do dom?nio ao gloss?rio ub?quo.",
                )
            )
    forbidden = {
        "PipelineDTO": "Use DTO de Orchestration espec?fico",
        "McpServerTool": "Use MCPServerToolSpec",
        "QualityReport": "Use nome espec?fico (ex.: ContractAuditReport)",
    }
    models_root = workspace_root / "src" / "corporate_engineer" / "models"
    if models_root.is_dir():
        for py in sorted(models_root.rglob("*.py")):
            try:
                content = py.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for alias, hint in forbidden.items():
                if re.search(rf"\bclass\s+{re.escape(alias)}\b", content):
                    rel = py.relative_to(workspace_root).as_posix()
                    violations.append(
                        ContractViolation(
                            contract_id="glossary-drift",
                            severity=ContractSeverity.WARN,
                            detail=f"Alias proibido `{alias}` em {rel}.",
                            remediation=hint,
                        )
                    )
    return violations


_ENCODING_TARGET_FILES: tuple[str, ...] = (
    "state.md",
    ".agents/orchestration/improvement-backlog.md",
)

_ENCODING_TARGET_DIRS: tuple[str, ...] = (
    "docs/standards",
    "docs/specs",
    "docs/adr",
)

_MOJIBAKE_MARKERS: tuple[str, ...] = (
    "\u00c3\u00a7",  # ??
    "\u00c3\u00a3",  # ??
    "\u00c3\u00a1",  # ??
    "\u00c3\u00a9",  # ??
    "\u00c3\u00ad",  # ??
    "\u00c3\u00b3",  # ??
    "\u00c3\u00ba",  # ??
    "\u00c3\u201a",  # ??
    "\u00c2\u00bb",  # ??
    "\u00c2\u00ab",  # ??
    "\u00e2\u20ac\u2122",  # ???
    "\u00e2\u20ac\u0153",  # ???
    "\u00e2\u20ac\u201d",  # ??? (close quote mojibake)
    "\u00e2\u20ac\u201c",  # ??? open
    "\u00e2\u20ac\u2018",  # ???
    "\u00e2\u20ac\u00a2",  # ???
    "\u00e2\u20ac\u201d",  # ???
    "\u00e2\u20ac\u201c",  # ???
)


def _iter_encoding_targets(workspace_root: Path) -> list[Path]:
    files: list[Path] = []
    for rel in _ENCODING_TARGET_FILES:
        path = workspace_root / rel
        if path.is_file():
            files.append(path)
    for rel_dir in _ENCODING_TARGET_DIRS:
        base = workspace_root / rel_dir
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix.lower() in {".md", ".txt", ".json", ".yaml", ".yml"}:
                files.append(path)
    # unique, stable
    seen: set[Path] = set()
    out: list[Path] = []
    for path in files:
        rp = path.resolve()
        if rp in seen:
            continue
        seen.add(rp)
        out.append(path)
    return out


def check_encoding_hygiene(workspace_root: Path) -> list[ContractViolation]:
    """WARN on UTF-8/BOM/mojibake corruption in canonical docs (IMP-0132)."""
    violations: list[ContractViolation] = []
    for path in _iter_encoding_targets(workspace_root):
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        rel = path.resolve().relative_to(workspace_root.resolve()).as_posix()
        if raw.startswith(b"\xef\xbb\xbf"):
            violations.append(
                ContractViolation(
                    contract_id="encoding-hygiene",
                    severity=ContractSeverity.WARN,
                    detail=f"BOM UTF-8 indevido em arquivo canonico: {rel}.",
                    remediation="Remova o BOM e salve o arquivo como UTF-8 sem BOM.",
                )
            )
        text = raw.decode("utf-8", errors="replace")
        if "\ufffd" in text:
            violations.append(
                ContractViolation(
                    contract_id="encoding-hygiene",
                    severity=ContractSeverity.WARN,
                    detail=f"Caractere de substituicao (U+FFFD/mojibake) em: {rel}.",
                    remediation="Regrave o arquivo em UTF-8 limpo; revise o trecho corrompido.",
                )
            )
        found_markers = [m for m in _MOJIBAKE_MARKERS if m in text]
        if found_markers:
            sample = ", ".join(found_markers[:4])
            violations.append(
                ContractViolation(
                    contract_id="encoding-hygiene",
                    severity=ContractSeverity.WARN,
                    detail=f"Padrao de mojibake detectado em {rel} (marcadores: {sample}).",
                    remediation="Normalize o arquivo para UTF-8 correto; evite copiar texto com encoding quebrado.",
                )
            )
    return violations


def _pr_risk_level(text_lower: str) -> str:
    if any(token in text_lower for token in ("high", "alto", "crit")):
        return "HIGH"
    if any(token in text_lower for token in ("medium", "medio", "médio")):
        return "MEDIUM"
    if any(token in text_lower for token in ("low", "baixo")):
        return "LOW"
    return "UNKNOWN"


def _has_reasoning_section(text_lower: str) -> bool:
    markers = ("raciocinio", "raciocínio", "reasoning", "hipotese", "hipótese")
    decision_markers = ("decis", "trade-off", "tradeoff", "rollback")
    return any(m in text_lower for m in markers) and any(m in text_lower for m in decision_markers)


def check_pr_evidence(workspace_root: Path) -> list[ContractViolation]:
    """WARN/BLOCK when PR docs miss delivery evidence or reasoning (IMP-0133/IMP-0148)."""
    from corporate_engineer.quality.init_bootstrap import load_enforcement_mode

    pr_dir = workspace_root / "docs" / "pull_requests"
    if not pr_dir.is_dir():
        return []
    mode = load_enforcement_mode(workspace_root)
    violations: list[ContractViolation] = []
    for pr_file in sorted(pr_dir.glob("PR-*.md")):
        try:
            text = pr_file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        low = text.lower()
        if "turnover" in low or "somente document" in low or "somente docs/registro" in low:
            continue
        missing: list[str] = []
        has_risk = any(k in low for k in ("risco", "risk", "tier"))
        has_tests = any(
            k in low
            for k in (
                "red/green",
                "red",
                "green",
                "pytest",
                "evidencias de teste",
                "evid\xeancias de teste",
                "teste",
            )
        )
        has_gates = any(
            k in low for k in ("pre-flight", "preflight", "ruff", "mypy", "gate", "secret scan")
        )
        if not has_risk:
            missing.append("classificacao de risco/tier")
        if not has_tests:
            missing.append("evidencia de testes (RED/GREEN)")
        if not has_gates:
            missing.append("resultado de gates/pre-flight")
        rel = pr_file.relative_to(workspace_root).as_posix()
        if missing:
            violations.append(
                ContractViolation(
                    contract_id="pr-evidence",
                    severity=ContractSeverity.WARN,
                    detail=f"PR doc sem evidencia completa ({rel}): faltando {', '.join(missing)}.",
                    remediation="Preencha risco/tier, RED-GREEN e gates no PR doc (ou marque turnover explicitamente).",
                )
            )

        # IMP-0148: reasoning section required for MED/HIGH (WARN advisory, BLOCK strict).
        risk_level = _pr_risk_level(low)
        if risk_level in {"MEDIUM", "HIGH"} and not _has_reasoning_section(low):
            severity = ContractSeverity.BLOCK if mode == "strict" else ContractSeverity.WARN
            violations.append(
                ContractViolation(
                    contract_id="pr-reasoning",
                    severity=severity,
                    detail=(
                        f"PR doc de risco {risk_level} sem secao de raciocinio ({rel}). "
                        "Inclua problema, hipoteses, opcoes, decisao, trade-off, testes e rollback."
                    ),
                    remediation=(
                        "Adicione secao '## Raciocinio' (ou use python -m corporate_engineer.cli reasoning-report)."
                    ),
                )
            )
    return violations


def check_flaky_quarantine(workspace_root: Path) -> list[ContractViolation]:  # noqa: C901, PLR0912
    """WARN on expired/invalid flaky quarantine entries (IMP-0135)."""
    import tomllib
    from datetime import date

    quarantine_path = workspace_root / "tests" / "flaky_quarantine.toml"
    if not quarantine_path.is_file():
        return [
            ContractViolation(
                contract_id="flaky-quarantine",
                severity=ContractSeverity.WARN,
                detail="Arquivo de quarentena de flakes ausente (tests/flaky_quarantine.toml).",
                remediation="Crie tests/flaky_quarantine.toml (pode estar vazio) para rastrear flakes.",
            )
        ]
    try:
        data = tomllib.loads(quarantine_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, tomllib.TOMLDecodeError) as exc:
        return [
            ContractViolation(
                contract_id="flaky-quarantine",
                severity=ContractSeverity.WARN,
                detail=f"flaky_quarantine.toml invalido: {exc}",
                remediation="Corrija o TOML; mantenha entradas [[quarantine]] com test/reason/owner/expires.",
            )
        ]

    entries = data.get("quarantine", [])
    if not isinstance(entries, list):
        return [
            ContractViolation(
                contract_id="flaky-quarantine",
                severity=ContractSeverity.WARN,
                detail="flaky_quarantine.toml: chave 'quarantine' deve ser uma lista.",
                remediation="Use [[quarantine]] para cada entrada.",
            )
        ]

    violations: list[ContractViolation] = []
    today = date.today()
    for idx, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            violations.append(
                ContractViolation(
                    contract_id="flaky-quarantine",
                    severity=ContractSeverity.WARN,
                    detail=f"Entrada {idx} invalida (nao e tabela).",
                    remediation="Use [[quarantine]] com campos test/reason/owner/expires.",
                )
            )
            continue
        test_name = str(entry.get("test", "")).strip()
        owner = str(entry.get("owner", "")).strip()
        reason = str(entry.get("reason", "")).strip()
        expires_raw = str(entry.get("expires", "")).strip()
        if not test_name:
            violations.append(
                ContractViolation(
                    contract_id="flaky-quarantine",
                    severity=ContractSeverity.WARN,
                    detail=f"Entrada {idx} sem 'test'.",
                    remediation="Informe o nodeid do teste em quarentena.",
                )
            )
        if not owner:
            violations.append(
                ContractViolation(
                    contract_id="flaky-quarantine",
                    severity=ContractSeverity.WARN,
                    detail=f"Entrada {idx} ({test_name or 'sem test'}) sem 'owner'.",
                    remediation="Defina owner (IMP-XXXX ou responsavel).",
                )
            )
        if not reason:
            violations.append(
                ContractViolation(
                    contract_id="flaky-quarantine",
                    severity=ContractSeverity.WARN,
                    detail=f"Entrada {idx} ({test_name or 'sem test'}) sem 'reason'.",
                    remediation="Descreva o motivo da flakiness.",
                )
            )
        if not expires_raw:
            violations.append(
                ContractViolation(
                    contract_id="flaky-quarantine",
                    severity=ContractSeverity.WARN,
                    detail=f"Entrada {idx} ({test_name or 'sem test'}) sem 'expires'.",
                    remediation="Defina data limite YYYY-MM-DD para revisao/remocao.",
                )
            )
        else:
            try:
                expires = date.fromisoformat(expires_raw)
            except ValueError:
                violations.append(
                    ContractViolation(
                        contract_id="flaky-quarantine",
                        severity=ContractSeverity.WARN,
                        detail=f"Entrada {idx} ({test_name or 'sem test'}) com expires invalido: {expires_raw}.",
                        remediation="Use formato YYYY-MM-DD.",
                    )
                )
            else:
                if expires < today:
                    violations.append(
                        ContractViolation(
                            contract_id="flaky-quarantine",
                            severity=ContractSeverity.WARN,
                            detail=f"Quarentena expirada: {test_name or 'sem test'} (expires={expires_raw}).",
                            remediation="Corrija o teste e remova da quarentena, ou renove com justificativa.",
                        )
                    )
    return violations


def check_traceability_matrix(workspace_root: Path) -> list[ContractViolation]:
    """BLOCK REQ MEDIUM/HIGH without test citation or BDD scenario (IMP-0152)."""
    from corporate_engineer.quality.traceability_matrix import build_traceability_matrix

    matrix = build_traceability_matrix(workspace_root)
    violations: list[ContractViolation] = []
    for gap in matrix.gaps:
        violations.append(
            ContractViolation(
                contract_id="req-traceability",
                severity=ContractSeverity.BLOCK,
                detail=f"{gap.req_id} ({gap.ticket}, {gap.risk_level}): {gap.reason}",
                remediation=(
                    "Adicione teste em tests/**/*.py citando o REQ-ID ou cenario BDD "
                    "em tests/features/ (IMP-0152)."
                ),
            )
        )
    return violations
