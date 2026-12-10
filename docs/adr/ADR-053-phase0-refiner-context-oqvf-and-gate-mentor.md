# ADR-053: Fase 0 Ordenada (Refiner → Contexto → `o-que-voce-faria`) & Staff Mentor Obrigatório nos Dois Gates

- **Status**: Aceito (implementado com TDD)
- **Data**: 2026-12-09
- **Ticket / Melhoria**: ajuste de protocolo do Corp-Pipeline
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Drivers de Decisão

O protocolo da Fase 0 estava descrito apenas como "Context Initialization (`state.md` & Ambiente)". Na prática, o `PreInvocation` já executava o `ContextAwarePromptRefiner`, o `EnvironmentDoctor` e o `FrontierStaffAdvisorEngine`, mas:

1. **Ordem implícita e não contrato**: o `EnvironmentDoctor` rodava **depois** do parecer do `o-que-voce-faria` no `ProactiveAnticipator`, ou seja, o especialista opinava antes de o contexto de ambiente estar injetado.
2. **Ambiguidade sobre o primeiro passo**: nada no protocolo garantia que o input bruto do usuário fosse refinado **antes** de qualquer análise.
3. **Staff Mentor ausente nos Gates**: o `staff-mentor` disparava no `PreInvocation`, mas os métodos `step_gate_1` / `step_gate_2` do `AutonomousEngineeringGraph` só executavam o `frontier-staff-advisor`; a mentoria não era um artefato formal do Gate.

## 2. Decisão

A Fase 0 passa a ter ordem **obrigatória e explícita**:

```
input do usuário
  → (a) Prompt Refiner
  → (b) Injeção de contexto (sysinit / doctor / state.md / git)
  → (c) o-que-voce-faria (Staff+ × PhD sobre original + refinado + contexto)
  → Fase 1 (Discovery, grill-me_v2, plan_v2)
```

E o **Staff Mentor passa a ser anexado obrigatoriamente aos dois Gates** (`Gate 1` e `Gate 2`), como campo `mentor_summary` do `GateAdvisoryReport` e como contrato completo (`gate_1_mentor` / `gate_2_mentor`) no `AgentState.contracts`.

## 3. Implementação

| Camada | Mudança |
|---|---|
| `orchestrator/anticipator.py` | `EnvironmentDoctor.run()` movido para imediatamente após `refiner.refine()`; o parecer `o-que-voce-faria` (`advise_gate_1`) vem depois do contexto. |
| `models.py` | `GateAdvisoryReport.mentor_summary: str = ""` (retrocompatível). |
| `orchestrator/graph.py` | `StaffMentorEngine` instanciado no grafo; `step_gate_1` / `step_gate_2` geram o brief e o anexam ao relatório e aos contratos. |
| Protocolo | `.agents/skills/corp-pipeline/SKILL.md`, `.agents/rules/corp-pipeline-orchestrator.md` e `.agents/workflows/pipeline.md` atualizados. |

## 4. Consequências

- **Positivas**: o `o-que-voce-faria` decide com contexto real já injetado; Gates entregam explicitamente advisor + mentor; o campo novo é opcional, sem quebra de consumidores.
- **Negativas / mitigação**: o `EnvironmentDoctor` executa um pouco mais cedo no turno (custo já existente, cache preservado com `use_cache=True`); o brief do mentor adiciona trabalho determinístico por Gate (ancorado em AST, sem LLM obrigatório).

## 5. Ressalvas e Desalinhamentos Resolvidos (segunda onda)

| # | Achado | Resolução |
|---|---|---|
| R1 | Refiner rodava sem contexto | `ContextAwarePromptRefiner.refine()` agora **consome** `extra_context` (antes o parâmetro era morto) e o antecipador injeta o resumo do `EnvironmentDoctor` no metaprompt já refinado, preservando o invariante single-pass do ADR-052. |
| R2 | Mentor antes do advisor | `o-que-voce-faria` emite a decisão primeiro; o `staff-mentor` ensina a decisão depois (ordem invertida para `advise_gate_1 → build_brief`). |
| R3 | `o-que-voce-faria` em `LOW`/bypass | Parecer só é gerado quando `risk != LOW` e o prompt não é bypass (Gate 1 seria pulado). |
| O1 | Fase 0 prometia `sysinit` + `state.md` | `state.md` é injetado no `SessionStart` (hook dedicado) e `sysinit` é comando explícito; o `PreInvocation` cobre o contexto de ambiente. Divisão documentada no protocolo. |
| O2 | `doctor.run(fix=False)` vs Resolution-First | Hook vivo passa a usar `fix=True` (apenas escopo `SAFE_LOCAL`, com cache). |
| O3 | Gate 2 avaliado antes da auditoria | O parecer do Gate 2 (Advisor + Mentor) só é emitido após `audit_passed` e ausência de `no_executor`. |
| O4 | `wiring_passed=True` fora do modo estrito | Gate 2 recebe o resultado real de `run_wiring_audit()`. |
| O5 | Advisor/dialético executados duas vezes | Decisão registrada: Fase 0 = preview rápido sobre o prompt; Gate = parecer autoritativo sobre o plano endurecido. Deduplicação profunda entra no contrato do `IMP-0063`. |
| O6 | Ordem dos tags do hook não refletia execução | Tags reordenadas para `doc → ref → rt → adv → mentor → pipe → fb`. |

## 6. Evidência TDD

- `tests/test_phase0_order_and_gate_mentor.py`:
  - ordem de chamadas `refiner < context < o-que-voce-faria` no `ProactiveAnticipator`;
  - `GateAdvisoryReport.mentor_summary` default `""` (retrocompatibilidade);
  - `step_gate_1` / `step_gate_2` produzem `MENTOR:*`, atualizam `state.gate_*_advisory` e gravam `gate_*_mentor` nos contratos.
- Suítes relacionadas: `tests/test_frontier_advisor_and_gates.py`, `tests/test_staff_mentor_engine.py`, `tests/test_complete_pipeline_phases.py` verdes.
