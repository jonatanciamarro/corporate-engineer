# PR-CORP-046 -- feat(orchestrator,cli,mcp,agents): IMP-0045 -- Staff Tech Lead & Mentor Engine Automático (ADR-038)

> **Branch**: `feat/IMP-0045-staff-mentor-engine`
> **Base**: `main`
> **ADR**: `docs/adr/ADR-038-staff-tech-lead-mentor-and-interview-engine.md`
> **Data**: `2026-11-29`
> **Pre-Flight**: `APPROVED (453/453 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0045` |
| Categoria | `CAPABILITY` / `TRANSCENDENCE` |
| Título | Staff Tech Lead & Mentor Engine Automático (Analogia Leiga + Raio-X/Macetes + Defesa STAR + Banca Simulada) |
| ADR | `ADR-038` |
| Branch | `feat/IMP-0045-staff-mentor-engine` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Pytest | PASS | `453 passed in 72.10s` (`.venv\Scripts` no `PATH`) -- `EXIT=0` |
| Ruff check | PASS | `All checks passed!` -- `EXIT=0` |
| Ruff format | PASS | `196 files already formatted` -- `EXIT=0` |
| Mypy | PASS | `0 issues` (`111 source files`) -- `EXIT=0` |
| Secret Scanner | PASS | `0 secrets` -- `EXIT=0` |
| CLI Wiring Audit | PASS | `50/50` módulos conectados (`0` órfãos) -- `EXIT=0` |

## 3. Resumo das Mudanças

- **DTOs Imutáveis (`src/corporate_engineer/models.py`)**: 7 novos modelos `_FrozenDTO` (`StaffMentorDepth`, `LaymanAnalogyBlock`, `ProductionTipBlock`, `InterviewDefenseBlock`, `StaffQuizQuestion`, `StaffQuizFeedback`, `StaffBriefReport`) e campos retrocompatíveis `staff_brief` / `staff_brief_summary` em `AnticipationPlan`.
- **Motor Pedagógico & Entrevista (`src/corporate_engineer/orchestrator/staff_mentor.py`)**: `StaffMentorEngine` ancorado em AST (`CachedASTCodebaseIndexer`), `BlastRadiusAnalyzer` e `AdversarialLoopCoordinator`, com disparo adaptativo por risco (`QUICK_TIP` em `LOW`, `FULL_STAFF_DOSSIER` em `MEDIUM`/`HIGH` com 3 camadas progressivas + `evaluate_quiz_answer()` para Banca Simulada L6/Staff).
- **Acoplamento Automático (`anticipator.py`, `hooks_runner.py`, `.agents/`)**: `ProactiveAnticipator.anticipate()` gera `staff_brief` automaticamente; `PreInvocation` injeta `MENTOR:TIP` / `MENTOR:FULL(...)` dentro do limite `<= 300` chars; regra `always_on`, `corp-pipeline`, `plan_v2`, skill `DAILY` `staff-mentor` e persona `staff-tech-lead-mentor.md` automatizam o fluxo no chat.
- **CLI, MCP Read-Only & Auto-Wiring**: subcomando `corporate-engineer staff-brief`, 8ª ferramenta MCP read-only `staff_brief` (`mutating=False` com confinamento estrito de caminhos), exportação em `__all__`, mapeamento `"mentor"` em `ContextAwarePromptRefiner.DOMAIN_KEYWORDS` e sincronização dos registros em `.agents/orchestration/`.

## 4. Evidência Shift-Left TDD

- **RED**: `tests/test_staff_mentor_engine.py` (`9 failed` antes da implementação).
- **GREEN**: `453/453 PASS` na suíte completa e `50/50` módulos wired no `CapabilityWiringAuditor`.
