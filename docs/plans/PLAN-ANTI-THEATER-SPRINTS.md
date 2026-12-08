# Roadmap Anti-Teatro em 4 Sprints (`corporate-engineer`)

> **Origem**: Auditoria Realidade vs. Teatro realizada em `2026-12-08` sobre código-fonte, hooks multi-harness, MCP, System-One, Quality Gates e Orquestrador.  
> **Estratégia**: Consolidar as 5 frentes identificadas em **4 Sprints coesas**, executadas **uma a uma** pelo ciclo completo do Corp-Pipeline (`Fase 0 → 1 → 1.5 → 1.6 → 1.7 → Gate 1 → Fase 2 TDD → Fase 3 → Fase 4 Pre-Flight → Gate 2 / Entrega PR → Fase 6 Turnover`).

---

## Visão Geral das 4 Sprints

| Sprint | ID Backlog | Frentes Cobertas | Objetivo Central | Dependências |
|---|---|---|---|---|
| **Sprint 1** | `IMP-0058` | **Frentes 4 + 5** | Blindagem real dos Hooks Multi-Harness (`PreToolUse`, `Stop`, `SessionStart`, `PreInvocation`) + Auditoria de Wiring rigorosa & Verificador Anti-Teatro (`audit --reality`) + compatibilidade honesta com sandbox Windows | Nenhuma (primeira da fila) |
| **Sprint 2** | `IMP-0060` | **Frente 3** | Fim da auto-certificação adversarial (`adversarial.py`): regras PT/EN + AST, ativação de juiz semântico NLI quando disponível, proibição de `VERIFIED` com `0/5` evidência (`UNKNOWN`) e `ChaosTestCase` executável | Sprint 1 |
| **Sprint 3** | `IMP-0061` | **Frente 2** | Swarm & MCP Hub reais (`hub.py`, `swarm.py`): eliminar `_default_handler` stub no `MCPEnterpriseHub`, conectar transportes reais (stdio/SSE/in-process), tornar escopo do `prompt` efetivo e distinguir `AGENT_EXECUTED` vs `STATIC_PROXY` vs `SKIPPED` | Sprints 1–2 |
| **Sprint 4** | `IMP-0062` | **Frente 1** | Orquestrador Principal honesto (`graph.py`): Gates 1/2 fail-closed por padrão, `step_tdd()` com validação RED real, fim de `SUCCESS` cosmético em `dry_run`, loop real `AUDIT -> IMPLEMENT` (até 3 tentativas) e remoção/substituição de stubs mortos | Sprints 1–3 |

---

## Sprint 1 — `IMP-0058`: Hooks Multi-Harness Reais + Verificador Anti-Teatro (`audit --reality`)

### Escopo Mapeado
1. **Hooks `PreToolUse` & Multi-Harness (`pre_tool_security_guard.py`, `tool_security_guard.py`, `harness_hook.py`, `.opencode/plugins/corp-pipeline/index.js`, `.agents/hooks.json`)**:
   - Fechar brecha de `MultiEdit` (`edits[]`) tanto no `harness_hook.py` (Claude/Codex) quanto no `toHookPayload` do plugin OpenCode.
   - Avaliar política fail-closed configurável quando `pre_tool_security_guard` ou os adaptadores falharem/estourarem timeout (com escape hatch explícito).
   - Cobrir execução de comandos shell no Antigravity onde aplicável e garantir propagação real de bloqueios.
2. **Hook `Stop` (`session_turnover_gate.py`, `harness_hook.py`, `.opencode/plugins/corp-pipeline/index.js`)**:
   - Eliminar o teatro de `stdout={}` + descarte silencioso de `stderr`: checar `state.md` sync, working tree sujo, branch não-pushada e `run_wiring_audit(strict_reachability=True)`.
   - Emitir saída estruturada legível pelo harness (Antigravity, OpenCode, Claude Code, Codex) com bloqueio ou aviso injetado ao agente sem depender apenas de `stderr`.
3. **Higiene de `SessionStart` & `PreInvocation` (`session_start.py`, `hooks_runner.py`, `pr_link_generator.py`)**:
   - Remover confiança cega no texto antigo do `state.md` em `session_start.py` (usar cache leve / estado git real / indicação honesta de último check).
   - Remover trabalho duplicado/triplicado em `hooks_runner.py` (`Refiner` + `_pipeline_preview` re-executando `Dialectics`/`Advisor`) e emitir `FallbackEvent` explícito se `_pipeline_preview` falhar.
   - Conectar ou classificar explicitamente `pr_link_generator.py`.
4. **Auditoria de Wiring Rigorosa & `audit --reality` (`wiring_auditor.py`, `cli/commands/quality.py`, `mcp/server.py`, `models.py`)**:
   - Endurecer `CapabilityWiringAuditor`: popular `orphan_symbols` e exigir evidência real de teste por módulo/símbolo além de mera menção textual AST.
   - Criar `RealityAudit` (`audit --reality` / `reality_audit` MCP read-only se aplicável) testando contratos ponta a ponta nos payloads reais de cada harness e classificando capacidades em `REAL_ENFORCED` | `DETERMINISTIC_PROXY` | `COSMETIC_OR_NOOP`.
   - Tratar limites de sandbox Windows observados (`WinError 1314` em symlink e `asyncio.run` em `test_agent_tracer_async_context_isolation`) com testes alternativos/guards explícitos sem mascarar falhas reais.

---

## Sprint 2 — `IMP-0060`: Dialética Adversarial Real & Anti-Auto-Certificação (`adversarial.py`)

### Escopo Mapeado
1. **Regras bilíngues (PT/EN) + análise estrutural AST** em `AdversarialRedTeam.attack()` para impedir bypass trivial em planos escritos em inglês.
2. **Oráculo / Juiz Semântico real**: ativar `judge_engine` (ex.: `ONNXNLIDecisionEngine` local quando disponível, com telemetria clara de fallback) em vez de depender exclusivamente de `enable_semantic_judge=False`.
3. **Quebra da auto-certificação**: separar as estratégias geradas por `ArchitectureTranscender.transcend()` das palavras-chave de aprovação de `re_verify()`, exigindo verificação estrutural real do plano/diff e proibindo aprovação automática na iteração 1 por template.
4. **Proibição de `VERIFIED` sem evidência**: quando todos os 5 eixos permanecerem `UNKNOWN` (`confidence=0.0`), emitir status explícito (`INSUFFICIENT_EVIDENCE` ou `HARDEN_REQUIRED` sob modo estrito), nunca `VERIFIED`.
5. **Chaos Matrix executável**: evoluir `ChaosTestCase` para gerar/executar probes verificáveis (AST/pytest/sandbox) vinculados a alvos reais.

---

## Sprint 3 — `IMP-0061`: Swarm Real & MCP Hub Conectado (`hub.py`, `swarm.py`)

### Escopo Mapeado
1. **Conectar `MCPEnterpriseHub` (`hub.py`)**:
   - Remover `_default_handler` stub silencioso (`{"status": "ok"}`) do `load_config()`.
   - Ligar transportes reais (`StdioMCPClient`, `RemoteMCPSSEClient` ou ponte in-process para `CorporateEngineerMCPServer`) ou marcar o servidor como `UNAVAILABLE` / falhar explicitamente se não houver transporte válido.
2. **Remover teatro do `SwarmCoordinator` (`swarm.py`)**:
   - Fornecer contrato e executor plugável real (`role_executor`) + ferramentas reais do Hub conectado em `create_swarm` / `run_fan_out`.
   - Fazer os analisadores determinísticos respeitarem o escopo do `prompt`/arquivos alvo em vez de varrer o workspace inteiro ignorando o `prompt`.
   - Separar explicitamente no `SwarmConsensusReport` o que foi `AGENT_EXECUTED` vs `STATIC_PROXY` vs `SKIPPED` (impedindo consenso `APPROVED` se papéis críticos ficaram sem execução real).

---

## Sprint 4 — `IMP-0062`: Orquestrador Principal Honesto & Loop Real (`graph.py`)

### Escopo Mapeado
1. **Gates 1 e 2 Fail-Closed por padrão**:
   - `AutonomousEngineeringGraph.run_pipeline()` não deve auto-aprovar `CONFIRM` silenciosamente quando `gate_handler=None`, especialmente ignorando `DENY` do `FrontierStaffAdvisor`. Exigir handler explícito ou flag CLI `--auto-approve-gates` registrada no relatório.
2. **TDD & Execução Real**:
   - `step_tdd()` deve validar execução real do teste alvo (RED antes, GREEN depois) via `SurgicalTestRunner` / executor em vez de apenas anexar uma string em `state.test_files`.
   - `dry_run=True` deve retornar status explícito `DRY_RUN_SIMULATED` (jamais `status="SUCCESS"` mascarado).
3. **Loop `AUDIT -> IMPLEMENT` & Limpeza de Stubs**:
   - Implementar o retry real `AUDIT -> IMPLEMENT` (teto de 3 tentativas, espelhando `PIPELINE_TRANSITIONS`) no `run_pipeline()`.
   - Substituir/remover os stubs `execute_step()` (`dag --trace`) e `ExecutionGraph` sem loop de execução.
