## Resumo

SDD formal (`IMP-0125`, ADR-069, plano `docs/plans/PLAN-IMP-0125-sdd-formal.md`): specs versionáveis por `IMP` com rastreabilidade requisito↔teste.

- `docs/specs/IMP-XXXX/{requirements,design,tasks}.md` com IDs estáveis `REQ-IMP-XXXX-NN` (link bidirecional ADR↔spec).
- Checker read-only `_check_spec_traceability` no `ContractEnforcer` (`audit --contracts`, escopos `docs`/`all`), sem módulo novo.
- Matching determinístico (Degrau 0): requisito sem citação em teste = `WARN`; citação sem requisito = `WARN`; ID duplicado = `WARN`; segredo na spec = `BLOCK`; caminho absoluto local = `WARN`; sem `docs/specs/` = no-op.
- Pilotos: `docs/specs/IMP-0125/` (auto-spec) e `docs/specs/IMP-0124/` (fixture retroativa do ADR-068).
- Wiring: `corp-pipeline` SKILL (Fase 1.3/Gate 1) e `plan_v2` SKILL exigem spec SDD para `MEDIUM/HIGH`.

## Evidências (Fases 0–4)

- Fase 0: refiner domínio `quality`; `sysinit` READY 7/7; `frontier-staff-advisor` GATE_1 = `CONFIRM`.
- Fase 1: `grill-me_v2` executado literalmente (5 níveis via `ask_question`: escopo novos MEDIUM/HIGH, `docs/specs`+enforcer, IDs determinísticos, segredo BLOCK, órfãos WARN→ratchet); `plan_v2` emitido; dialética `VERIFIED` (0 vuln, LOW).
- RED: `tests/test_spec_traceability_imp0125.py` **7 failed, 1 passed** (motivo esperado: checker/specs/wiring ausentes; no-op passou).
- GREEN: **8 passed** (checker + pilotos + wiring). Contratos-alvo: **30 passed**.
- Pre-flight: ruff 0; mypy 0 (214 arquivos); secret scan PASS; `audit --wiring --strict` PASS (secret+wiring+strict tests); `audit --contracts` PASS na branch (sem violações `spec-traceability`; em `main` pré-branch só BLOCK `branch-discipline` esperado + WARNs pré-existentes ADR-003/004).

## Rollback

Remover `spec-traceability` de `_SCOPES` + método/helpers + `docs/specs/` + bump estrutural; `audit --contracts` volta ao comportamento anterior.
