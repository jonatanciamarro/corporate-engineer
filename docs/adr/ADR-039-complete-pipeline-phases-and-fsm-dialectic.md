# ADR-039: Unificação das Fases Completas do Corp-Pipeline (Red Team 1.5, Transcendência 1.6 e Re-Verificação 1.7 no Pipeline Principal & FSM) (`IMP-0046`)

- **Status**: Aceito (Accepted) — Implementado via `IMP-0046` na branch `feat/IMP-0046-complete-pipeline-phases`
- **Data**: 2026-11-29
- **Autores / Decisores**: Corp-Pipeline Master Orchestrator & Engenheiro Responsável
- **Ticket / Contexto**: `IMP-0046` / Alinhamento integral entre o protocolo `corp-pipeline-orchestrator.md`, a skill `corp-pipeline/SKILL.md` e a máquina de estados `AutonomousEngineeringGraph`

---

## 1. Contexto e Declaração do Problema

Após os marcos `IMP-0026` (`ADR-028`), `IMP-0043` (`ADR-037`) e `IMP-0045` (`ADR-038`), o loop dialético tri-fásico (`AdversarialRedTeam` 1.5 → `ArchitectureTranscender` 1.6 → `Re-Verification & Chaos Matrix` 1.7) já existia no módulo `adversarial.py`, na CLI `dialectic`, na ferramenta MCP `dialectic` e no `PreInvocation` (`ProactiveAnticipator`). Contudo, o **pipeline principal do orquestrador** ainda apresentava três lacunas estruturais:

1. **Protocolo Principal (`corp-pipeline-orchestrator.md`)**: A Seção 2 exibia apenas `PHASE 0` a `PHASE 6` sem explicitar no fluxo principal as sub-fases `1.5 (Red Team)`, `1.6 (Transcendência)`, `1.7 (Re-Verificação & Chaos Matrix)`, `Gate 1`, `Shift-Left TDD (RED → GREEN)` e `Gate 2 (push pré-PR)`.
2. **Skill Principal (`corp-pipeline/SKILL.md`)**: Ainda listava apenas 5 fases (`Fase 1` a `Fase 5`), omitindo `Fase 0` (Context Initialization & Discovery/Routing), `Fases 1.5 / 1.6 / 1.7` (antes do Gate 1 e alimentando a Fase 2 TDD com a `Chaos Matrix`) e `Fase 6` (Melhoria Contínua & turnover do `state.md`).
3. **Runtime FSM (`models.py`, `orchestrator/graph.py`, `cli/commands/orchestrator.py`)**: `AgentState.phase`, `DAG_PHASES`, `DAG_TRANSITIONS` e `fsm_to_mermaid()` modelavam apenas `PLANNING -> TDD -> IMPLEMENT -> AUDIT -> DELIVER`. `step_plan()` saltava direto de `PLANNING` para `TDD`, e `run_pipeline()` rodava `AdversarialLoopCoordinator` inline sem transições FSM explícitas (`RED_TEAM`, `TRANSCENDENCE`, `REVERIFY`), sem checkpoints dedicados, sem persistência no `AgentState` e sem bloqueio explícito sob `strict_audit=True` quando `HARDEN_REQUIRED`.

---

## 2. Opções Consideradas

| Critério | Opção A: Unificação Total Protocolo + FSM Retrocompatível (Escolhida) | Opção B: Somente Documentação (`.agents/`) |
|---|---|---|
| **Paridade Runtime vs Protocolo** | 100% alinhado: Fases 0 → 1 → 1.5 → 1.6 → 1.7 → Gate 1 → 2 → 3 → 4 → 5/Gate 2 → 6 no código e nas regras | Código (`graph.py`/`dag`) continuaria exibindo apenas 5 fases sem Red Team/Transcendência |
| **Compatibilidade Retroativa** | `step_plan(plan_text)` preserva default `include_adversarial=False` (`-> TDD`) para callers legados; `run_pipeline()`, `execute_step()`, `DAG_PHASES` e `fsm_to_mermaid()` adotam ciclo completo | Zero risco de código, mas mantém dívida técnica |
| **Observabilidade & Checkpoints** | Spans OTel e checkpoints persistidos para `RED_TEAM`, `TRANSCENDENCE` e `REVERIFY` | Sem visibilidade no `dag --mermaid` ou `.checkpoints/` |

---

## 3. Decisão de Arquitetura

1. **Contratos DTO Imutáveis (`src/corporate_engineer/models.py`)**:
   - Estender `AgentState` (`_FrozenDTO`) com campos retrocompatíveis: `adversarial_verdict: AdversarialVerdict | None = None`, `chaos_matrix: list[ChaosTestCase] = Field(default_factory=list)`, `structural_invariants: list[str] = Field(default_factory=list)` e `phase_history: list[str] = Field(default_factory=list)`.
2. **FSM Completa no `AutonomousEngineeringGraph` (`src/corporate_engineer/orchestrator/graph.py`)**:
   - Adicionar `step_red_team()`, `step_transcend()` e `step_reverify()` com spans OTel dedicados (`dag.node.red_team`, `dag.node.transcendence`, `dag.node.reverify`) e preservação estrita de imutabilidade via `model_copy(update=...)`.
   - `step_plan(plan_text, *, include_adversarial: bool = False)` mantém `-> TDD` por padrão para compatibilidade com callers existentes e transiciona para `RED_TEAM` quando `include_adversarial=True` (usado por `run_pipeline()` e `execute_step()`).
   - `step_reverify(..., strict_adversarial=True)` bloqueia o avanço para `TDD` caso o veredito seja `HARDEN_REQUIRED` ou `REJECTED`.
   - `run_pipeline()` percorre explicitamente `PLANNING -> RED_TEAM -> TRANSCENDENCE -> REVERIFY -> TDD -> IMPLEMENT -> AUDIT -> DELIVER`, propagando `chaos_matrix` para `details["chaos_tdd_scenarios"]` e salvando checkpoints por fase.
   - `fsm_to_mermaid()` e `DAG_PHASES` / `DAG_TRANSITIONS` (`cli/commands/orchestrator.py`) passam a expor o ciclo completo com `RED_TEAM`, `TRANSCENDENCE` e `REVERIFY`.
3. **Alinhamento do Protocolo & Skill (`.agents/`)**:
   - Atualizar `.agents/rules/corp-pipeline-orchestrator.md`, `.agents/skills/corp-pipeline/SKILL.md` e `.agents/orchestration/workflow-registry.md` para refletir o pipeline unificado completo (`Fase 0` a `Fase 6`, incluindo `1.5 Red Team`, `1.6 Transcendência`, `1.7 Re-Verificação & Chaos Matrix`, `Gate 1`, `Shift-Left TDD` e `Gate 2`).
4. **Auto-Wiring (`prompt/refiner.py`)**:
   - Mapear palavras-chave dialéticas (`red team`, `transcend`, `dialectic`, `reverify`, `chaos`) para o domínio `orchestrator` incluindo `src/corporate_engineer/orchestrator/adversarial.py`.

---

## 4. Estratégia de Rollback & Consequências

- **Blast Radius**: `models.py`, `orchestrator/graph.py`, `cli/commands/orchestrator.py`, `prompt/refiner.py`, `.agents/rules/corp-pipeline-orchestrator.md`, `.agents/skills/corp-pipeline/SKILL.md` e suítes em `tests/`.
- **Rollback**: Reversão atômica via `git revert` sem alteração de esquema em disco; checkpoints antigos continuam legíveis graças aos defaults seguros dos novos campos de `AgentState`.
