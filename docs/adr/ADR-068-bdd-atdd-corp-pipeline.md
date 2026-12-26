# ADR-068: BDD/ATDD no Corp-Pipeline — Cenários Gherkin como RED Executável (`IMP-0124`)

- **Status**: Aceito (Accepted) — piloto aprovado no Gate 1 de 2026-12-26; plano em `docs/plans/PLAN-IMP-0124-bdd-atdd-pilot.md`
- **Data**: 2026-12-26
- **Autores / Decisores**: Corp-Pipeline Master Orchestrator & Engenheiro Responsável

## Contexto & Motivação

Os critérios de aceite da Fase 1.2 (`grill-me_v2`) eram linguagem natural sem ponte executável para o RED da Fase 2 (Shift-Left TDD). O SDD do pipeline era informal (ADR + `plan_v2` + DTOs dispersos, sem rastreabilidade critério→teste). Faltava a camada BDD/ATDD que transforma o aceite negociado em teste que falha pelo motivo certo.

## Decisão

Adotar **BDD/ATDD via `pytest-bdd`** (dev-dep `pytest-bdd>=9.0.0`, nos grupos `dev` de `pyproject.toml`):

1. Tarefas `MEDIUM`/`HIGH`: critérios de aceite viram cenários Gherkin (`Given/When/Then`) em `tests/features/*.feature` com steps em `tests/step_defs/`, executados como parte do RED da Fase 2.
2. Steps testam **somente comportamento público** (API pública), nunca internals — anti-teatro e anti-fragilidade.
3. Tarefas `LOW` seguem no fast-path, sem `.feature` (sem cerimônia nova).
4. Cenário sem binding de step falha fechado (CHAOS-002).
5. Nenhum módulo `src/` novo: wiring via skill `corp-pipeline` (Fases 1.2/2) e workflow `pipeline.md` — Invariante 9 preservada.

Alternativas rejeitadas: parser Gherkin stdlib próprio (reinvenção/manutenção) e `behave` (segundo runner fora do pytest).

## Consequências

- Piloto: cenário público do contrato `state-size` (`tests/features/state_size_contract.feature`) provando o harness em comportamento existente; RED de verdade são os testes de wiring do `IMP-0124`.
- Rollback trivial: remover a dev-dep + `tests/features`/`tests/step_defs` + linhas nas skills/workflow; suíte anterior intacta.
- `IMP-0125` (SDD formal com rastreabilidade) deriva desta decisão: os cenários BDD são a camada executável dos requisitos.
