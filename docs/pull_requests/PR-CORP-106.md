## Resumo

Piloto **BDD/ATDD** no Corp-Pipeline (`IMP-0124`, plano em `docs/plans/PLAN-IMP-0124-bdd-atdd-pilot.md`):

- Critérios de aceite (Fase 1.2) viram cenários Gherkin (`Given/When/Then`) em `tests/features/*.feature`, executados via `pytest-bdd` como RED da Fase 2 — obrigatório apenas para `MEDIUM`/`HIGH`; fast-path `LOW` intocado.
- Steps finos somente sobre comportamento público (piloto: contrato `state-size` via `ContractEnforcer.audit`), nunca internals.
- Nenhum módulo `src/` novo (Invariante 9 preservada); wiring via skill `corp-pipeline` (Fases 1.2/2) e workflow `pipeline.md`.
- Decisão registrada no `ADR-068` (rejeitados: parser Gherkin próprio e `behave`).

## Escopo

- `pyproject.toml`: `pytest-bdd>=9.0.0` nos grupos `dev`.
- `tests/features/state_size_contract.feature` + `tests/step_defs/test_state_size_steps.py` (2 cenários).
- `tests/test_bdd_wiring_imp0124.py`: wiring skill/workflow + CHAOS-002 (binding ausente falha fechado).
- `.agents/skills/corp-pipeline/SKILL.md`, `.agents/workflows/pipeline.md`: contrato BDD nas Fases 1.2/2.
- `docs/adr/ADR-068-bdd-atdd-corp-pipeline.md` + `docs/adr/INDEX.md`.
- Backlog: `IMP-0124` → `IMPLEMENTED`; `IMP-0125`/`IMP-0126` seguem `SAVED_NOT_APPROVED`.

## Evidências (Fases 2–4)

- RED certificado na Fase 2: `ModuleNotFoundError: pytest_bdd` na coleta + wiring ausente (skill/workflow sem BDD) — 4 failed, 1 passed.
- GREEN na Fase 3: 7 passed (5 wiring/chaos + 2 cenários Gherkin), 0 retentativas.
- Pre-flight (Fase 4): pytest (suíte completa) **959 passed, 1 skipped** em 490.41s; `ruff check` 0; `ruff format --check` limpo (410 arquivos); `mypy` 0 (213 arquivos); secret scan PASS (0 vazamentos); `audit --wiring --strict`: Capability Auto-Wiring PASS + secret PASS (3 testes de launcher falharam no subprocesso do audit por PATH do sandbox resetado — isolados com PATH restaurado: 3 passed; cobertos pelos 959 da suíte completa); `audit --contracts` **PASS** na branch `feat/IMP-0124-bdd-atdd-pilot` (em `main` pré-branch o BLOCK `branch-discipline` é o esperado; WARNs residuais `state-dirty` pré-commit e `adr-sections` de ADR-003/004, pré-existentes).
- Dialética 1.5–1.7: `VERIFIED`, 0 vulnerabilidades, severidade máx. LOW. Frontier-staff-advisor: `CONFIRM` no Gate 1 e no Gate 2.

## Rollback

Remover a dev-dep `pytest-bdd` + `tests/features` + `tests/step_defs` + linhas nas skills/workflow; suíte anterior intacta. Nenhum código `src/` tocado.
