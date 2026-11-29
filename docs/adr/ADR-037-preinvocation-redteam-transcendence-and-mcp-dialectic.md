# ADR-037: Red Team + Transcendência Automáticos no `PreInvocation`, Planejamento `MEDIUM`/`HIGH` & Ferramenta MCP `dialectic`

- **Status**: Aceito (Accepted) — Implementado via IMP-0043
- **Data**: 2026-11-29
- **Autores / Decisores**: Corp-Pipeline Master Orchestrator & Engenheiro Responsável
- **Ticket / Contexto**: `IMP-0043` / Acoplamento do Loop Dialético Tri-Fásico (ADR-028) ao fluxo interativo do Antigravity (ADR-036)

---

## 1. Contexto e Declaração do Problema

Após o `IMP-0042` / `ADR-036`, o fluxo `AutonomousEngineeringGraph.run_pipeline()` já executava automaticamente o `ContextAwarePromptRefiner` e o `AdversarialLoopCoordinator` (Fases 1.5 → 1.6 → 1.7). Contudo, no fluxo interativo do chat Antigravity:
1. O hook `PreInvocation` (`proactive_advisor.py` → `hooks_runner.py`) executava apenas `ProactiveAnticipator.anticipate()`, que acionava o `PromptRefiner` e o `SystemOneRouter`, mas não executava o loop dialético (`AdversarialRedTeam` + `ArchitectureTranscender`) em tarefas de risco `MEDIUM` ou `HIGH`.
2. `CorporateEngineerMCPServer` (`src/corporate_engineer/mcp/server.py`) expunha 6 ferramentas read/audit (`blast_radius`, `eval_scorecard`, `audit_wiring`, `secret_scan`, `surgical_tests_plan`, `ast_symbols`), sem expor a ferramenta `dialectic` para inspeção completa da matriz de caos durante o planejamento.
3. As regras e workflows de planejamento (`.agents/rules/corp-pipeline-orchestrator.md`, `.agents/workflows/plan.md`, `.agents/skills/plan_v2/SKILL.md`) não exigiam a execução explícita do loop dialético em tarefas `MEDIUM`/`HIGH` antes do Gate 1.

---

## 2. Decisão de Arquitetura

1. **Contratos DTO (`src/corporate_engineer/models.py`)**:
   - Adicionar `adversarial_verdict: AdversarialVerdict | None` e `dialectical_summary: str` ao `_FrozenDTO` `AnticipationPlan` (mantendo compatibilidade retroativa com default `None`/`""`).
2. **Acoplamento no `ProactiveAnticipator` & `PreInvocation` (`anticipator.py`, `hooks_runner.py`)**:
   - Classificar prompts com palavras-chave de concorrência, resiliência, timeout ou arquitetura como `MEDIUM` (mantendo `LOW` para comandos operacionais em fast-path e `HIGH` para segurança/auth/tokens/mutações).
   - Para risco `MEDIUM`/`HIGH`, `ProactiveAnticipator.anticipate()` aciona `AdversarialLoopCoordinator.run_dialectical_loop()` e popula `adversarial_verdict` e `dialectical_summary`.
   - `generate_pre_invocation_hook_output()` injeta o tag compacto `RT:<STATUS>(v=<N>,c=<M>)` no resumo do turno 1 preservando rigorosamente o teto `<= 300` caracteres (`ADR-036`) e `{}` nos turnos subsequentes.
3. **Ferramenta MCP Read-Only `dialectic` (`mcp/server.py`)**:
   - Expor `dialectic` (`mutating=False`) no `CorporateEngineerMCPServer`, permitindo ao agente recuperar `RedTeamAttackReport`, `TranscendencePlan` e `chaos_matrix` durante o planejamento no chat.
4. **Protocolo de Planejamento (`.agents/`)**:
   - Acoplar a chamada obrigatória à tool MCP `dialectic` (ou CLI `dialectic`) para tarefas `MEDIUM`/`HIGH` antes do Gate 1 em `corp-pipeline-orchestrator.md`, `workflows/plan.md` e `skills/plan_v2/SKILL.md`.

---

## 3. Consequências e Trade-offs

- **Positivas**:
  - Paridade real entre a CLI (`run`) e o fluxo interativo do chat para detecção precoce de falhas estruturais e cenários de caos TDD.
  - Preservação integral da economia de contexto do `ADR-036` (`<= 300` chars no turno 1, zero spam nos turnos seguintes).
- **Mitigações**:
  - Fast-path bypass permanece ativo para risco `LOW`, evitando latência ou ruído em comandos operacionais simples.
