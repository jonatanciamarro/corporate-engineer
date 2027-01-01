"""Deterministic gate failure explanations (IMP-0150).

Every BLOCK should answer: why it blocked, risk, evidence, smallest safe unblock
step, and a copyable command.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class GateExplanation(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: str
    reason: str
    risk: str
    evidence: str
    unblock: tuple[str, ...]
    command: str


_COMMON: dict[str, dict[str, object]] = {
    "lint": {
        "reason": "Lint/formatacao falhou; codigo fora do padrao do repositorio.",
        "risk": "Baixo tecnico, mas bloqueia merge por qualidade inconsistente.",
        "unblock": (
            "Rode o lint com autofix.",
            "Revise o diff.",
            "Rode o lint novamente ate ficar limpo.",
        ),
        "command": "ruff check --fix . && ruff format . && ruff check .",
    },
    "tests": {
        "reason": "Teste falhou; comportamento esperado nao foi comprovado.",
        "risk": "Alto: pode indicar regressao ou bug real.",
        "unblock": (
            "Rode o teste que falhou isolado.",
            "Corrija a causa raiz (ou ajuste o teste se o contrato mudou de fato).",
            "Rode o recorte de testes afetados.",
        ),
        "command": "pytest -q <tests_ou_arquivo>",
    },
    "secret": {
        "reason": "Possivel segredo/dado sensivel detectado.",
        "risk": "Critico: vazamento de credencial/PII.",
        "unblock": (
            "Remova o segredo do codigo/arquivo.",
            "Troque a credencial (rotate) se for real.",
            "Use .env/secret manager e rode o scan de novo.",
        ),
        "command": "python .agents/skills/corp-pipeline/scripts/secret_scanner.py .",
    },
    "wiring": {
        "reason": "Modulo/capacidade desconectada (orfao) detectada.",
        "risk": "Medio: feature existe mas nao e alcancavel no fluxo real.",
        "unblock": (
            "Exporte no __all__/__init__ ou registre no CLI/hook/MCP.",
            "Adicione/ajuste teste de wiring.",
            "Rode o audit de wiring.",
        ),
        "command": "python -m corporate_engineer.cli audit --wiring",
    },
    "contract": {
        "reason": "Contrato de governanca violado.",
        "risk": "Medio/alto: perda de rastreabilidade ou gate enganoso.",
        "unblock": (
            "Leia o detalhe da violacao.",
            "Aplique o menor ajuste seguro indicado.",
            "Rode o audit de contratos.",
        ),
        "command": "python -m corporate_engineer.cli audit --contracts",
    },
}


def explain_gate_failure(kind: str, *, evidence: str = "", detail: str = "") -> GateExplanation:
    key = (kind or "contract").strip().lower()
    base = _COMMON.get(key, _COMMON["contract"])
    reason = str(base["reason"])
    if detail:
        reason = f"{reason} Detalhe: {detail}"
    return GateExplanation(
        kind=key,
        reason=reason,
        risk=str(base["risk"]),
        evidence=evidence or "(sem evidencia estruturada)",
        unblock=tuple(base["unblock"]),  # type: ignore[arg-type]
        command=str(base["command"]),
    )


def format_gate_explanation(ex: GateExplanation) -> str:
    lines = [
        f"## Gate bloqueado: {ex.kind}",
        f"- Motivo: {ex.reason}",
        f"- Risco: {ex.risk}",
        f"- Evidencia: {ex.evidence}",
        "",
        "## Como destravar (menor passo seguro)",
    ]
    for i, step in enumerate(ex.unblock, 1):
        lines.append(f"{i}. {step}")
    lines += [
        "",
        "Comando copiavel:",
        f"`{ex.command}`",
        "",
    ]
    return "\n".join(lines)


__all__ = ["GateExplanation", "explain_gate_failure", "format_gate_explanation"]
