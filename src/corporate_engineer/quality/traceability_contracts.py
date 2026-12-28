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
