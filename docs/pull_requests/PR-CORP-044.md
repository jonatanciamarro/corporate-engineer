# PR-CORP-044 -- feat(orchestrator,mcp): IMP-0043 -- Red Team + Transcendência no PreInvocation, Planejamento MEDIUM/HIGH & Tool MCP dialectic (ADR-037)

> **Branch**: feat/IMP-0043-preinvocation-redteam
> **Base**: main
> **ADR**: ADR-037-preinvocation-redteam-transcendence-and-mcp-dialectic.md
> **Data**: 2026-11-29
> **Pre-Flight**: APPROVED (444/444 PASS)

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | IMP-0043 |
| Categoria | ORCHESTRATION / ARCHITECTURE / CAPABILITY |
| Título | Red Team + Transcendência Automáticos no PreInvocation, Planejamento MEDIUM/HIGH & Tool MCP dialectic |
| ADR | ADR-037 |
| Branch | feat/IMP-0043-preinvocation-redteam |

## 2. Pre-Flight Final (Pós-Merge `origin/main`)

| Check | Resultado | Detalhe |
|---|---|---|
| Pytest | PASS | 444 passed -- EXIT=0 |
| Ruff check | PASS | All checks passed! -- EXIT=0 |
| Ruff format | PASS | All files formatted -- EXIT=0 |
| Mypy | PASS | 0 issues -- EXIT=0 |
| Secret Scanner | PASS | 0 secrets -- EXIT=0 |
| CLI Wiring Audit | PASS | Capability Auto-Wiring PASS |

## 3. Resumo das Mudanças

- **DTO Contracts (`models.py`)**: `AnticipationPlan` (`_FrozenDTO`) estendido com `adversarial_verdict: AdversarialVerdict | None` e `dialectical_summary: str`.
- **ProactiveAnticipator & PreInvocation (`anticipator.py`, `hooks_runner.py`)**: Classificação `MEDIUM` para termos de concorrência/resiliência/timeout/arquitetura; execução automática do `AdversarialLoopCoordinator` (Fases 1.5 -> 1.6 -> 1.7) em risco `MEDIUM`/`HIGH`; injeção compacta `RT:<STATUS>(v=<N>,c=<M>)` no turno 1 dentro do teto `<= 300` caracteres (`ADR-036`) e fast-path em `LOW`.
- **MCP Server (`mcp/server.py`)**: Adicionada a ferramenta read-only `dialectic` (`mutating=False`) expondo ataque Red Team, plano de Transcendência e `chaos_matrix`.
- **Protocolo de Planejamento (`.agents/`)**: Acoplamento mandatório da tool MCP `dialectic` (ou CLI `dialectic`) para risco `MEDIUM`/`HIGH` antes do Gate 1 em `corp-pipeline-orchestrator.md`, `workflows/plan.md` e `skills/plan_v2/SKILL.md`.
- **Sincronização `origin/main` (`2e51c85`, PR #41)**: Merge limpo preservando `PR-CORP-043.md`, `launch_mcp.py`, `assets/logo.svg` e promoção `IMP-0001`–`IMP-0042` para `VERIFIED`.

## 4. Evidência Shift-Left TDD

- **RED**: `tests/test_preinvocation_redteam_and_mcp_dialectic.py` (6 falhas, 1 passe esperado antes da implementação).
- **GREEN**: 444/444 PASS após a implementação e merge com `origin/main`.
