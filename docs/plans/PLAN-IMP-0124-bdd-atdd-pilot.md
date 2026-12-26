# PLAN-IMP-0124 — Piloto BDD/ATDD no Corp-Pipeline

> **Status**: `AWAITING_GATE_1` · **Risco**: MEDIUM · **RequestFeedback**: true
> **Fase 0**: refiner (domínio `quality`) + `sysinit` DEGRADED só por WARN de registro não commitado + doctor HEALTHY 5/5 + MCP 27/27; `frontier-staff-advisor` GATE_1 = `CONFIRM` (Degrau 3).
> **Fase 1.1 (discovery)**: sem `pytest-bdd`/`.feature` no pipeline vivo; blast radius de `quality/phase_contract.py` = 15 arquivos, 49 símbolos, 14 suítes de teste.

## 1. Problema & drivers

Critérios de aceite do `grill-me_v2` (Fase 1.2) são linguagem natural; a Fase 2 exige RED, mas nada liga um ao outro de forma executável. Sucesso do piloto: 1 cenário `.feature` sobre comportamento público rodando no pytest como RED da Fase 2, sem tocar suíte existente.

## 2. Matriz de trade-offs

| Critério | A (recomendada): `pytest-bdd` dev | B: parser Gherkin stdlib próprio | C: `behave` |
|---|---|---|---|
| Ecossistema | Integra ao pytest atual | Runner/parser novo em `tests/` | Segundo runner fora do pytest |
| Custo | 1 dev-dep pinada | Manutenção de parser+steps | 2 ecossistemas de teste |
| Risco | Supply-chain da dep (pinada, rollback trivial) | Reinventar wheel, steps frágeis | steps duplicados pytest/behave |
| Decisão | **Adotar no piloto** | Rejeitada | Rejeitada |

## 3. Contratos (shift-left)

- `tests/features/state_size_contract.feature`: cenário público — dado `state.md` ≤ 45 KB, quando o enforcer público roda, então `state-size` não bloqueia. Comportamento público, nunca internals.
- Steps finos em `tests/step_defs/` chamando a API pública do enforcer.
- Sem DTO/módulo `src/` novo → Invariante 9 preservada (zero órfão); wiring via `corp-pipeline` SKILL (Fases 1.2/2) + `.agents/workflows/pipeline.md`.
- Uso obrigatório só em MEDIUM/HIGH; fast-path LOW intocado.

## 4. Ameaças & dialética (1.5 → 1.7)

`dialectic` (MEDIUM, force-attack): **VERIFIED**, 0 vulnerabilidades, severidade máx. LOW, não bloqueado.
Invariantes derivados (transcendência): steps só sobre comportamento público; `.feature` sem dados sensíveis/caminhos absolutos; dep pinada e reversível; cenário piloto GREEN sobre comportamento existente prova o harness, RED de verdade são os testes de wiring do IMP-0124 escritos antes (Fase 2).

Chaos Matrix para a Fase 2:
- `CHAOS-001` (baseline da dialética): cancelamento/limpeza sem vazamento.
- `CHAOS-002`: `.feature` malformado (step sem binding) falha fechado, nunca passa silencioso.
- `CHAOS-003`: `state.md` > 45 KB em tmp → cenário reproduz o BLOCK do contrato (o outro lado do aceite).

## 5. Rollback & blast radius

Rollback: remover dev-dep + `tests/features` + `tests/step_defs` + linhas nas skills/workflow; suíte anterior intacta. Blast radius do código tocado: nulo em `src/`; risco concentrado em `pyproject.toml` (dev-dep) e nos testes novos.

## 6. Roteiro cirúrgico (pós-Gate 1)

1. Fase 2 RED: testes de wiring (skill/workflow citam BDD+`.feature`) + cenário executando via pytest-bdd (falha sem a dep/harness).
2. Fase 3 GREEN: dep pinada, feature+steps, edits mínimos nas skills/workflow; ADR sucinto registrando a decisão (a numerar).
3. Fase 4: pre-flight completo (pytest + ruff + mypy + secrets + `audit --wiring --strict`).
4. Gate 2 → branch `feat/IMP-0124-bdd-atdd-pilot` → push → PR.
