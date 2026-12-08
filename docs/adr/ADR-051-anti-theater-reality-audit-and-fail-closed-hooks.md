# ADR-051: Verificador Anti-Teatro (`audit --reality`), Hooks Fail-Closed & Hardening Multi-Harness (`IMP-0058`)

- **Status**: Aceito (Aguardando aprovação de Gate 1 para início do TDD)
- **Data**: 2026-12-08
- **Ticket / Melhoria**: `IMP-0058` (Sprint 1 de `PLAN-ANTI-THEATER-SPRINTS.md`)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Drivers de Decisão

A auditoria direta de Realidade vs. Teatro (`2026-12-08`) confirmou que o `RuntimeReachabilityAudit` (`IMP-0052` / `IMP-0055`) garante apenas **alcançabilidade AST por `import`**, mas não prova entrega de efeito real nos harnesses nem impede configurações permissivas ou hooks silenciosamente consultivos:

1. **Brechas em `PreToolUse`**: `pre_tool_security_guard.py`, `harness_hook.py` e `.opencode/plugins/corp-pipeline/index.js` fazem *fail-open* (`allow` / `null`) em erro interno ou timeout; além disso, chamadas `MultiEdit` (`edits[]`) passam texto vazio tanto no `harness_hook.py` (Claude/Codex) quanto no `toHookPayload()` (OpenCode), e `.agents/hooks.json` não possui matcher para comandos shell no Antigravity.
2. **Teatro no hook `Stop` (`session_turnover_gate.py`)**: o script grava `{}` em `stdout`, sai com código `0`, não verifica sincronização real de `state.md` nem branch local sem push (apesar da docstring), ignora `RuntimeReachabilityAudit` (`strict_reachability=False`) e escreve alertas apenas em `stderr` — que o `harness_hook.py` descarta no Claude Code e no Codex.
3. **`SessionStart` & `PreInvocation` redundantes/opacos**: `session_start.py` lê números estáticos de `state.md` sem ressalva de idade/cache, `hooks_runner.py` executa trabalho redundante (`Refiner` 2x; `Dialectic`/`Advisor` 2x via `_pipeline_preview`) antes de truncar em 300 chars e engole falhas do preview sem `FallbackEvent`; `pr_link_generator.py` permanece desconectado.
4. **Wiring permissivo & falhas do sandbox Windows**: `CapabilityWiringAuditor` aceita qualquer menção AST do nome de um símbolo como `has_test=True` e nunca popula `orphan_symbols`; na suíte smoke no sandbox Windows (`WDAGUtilityAccount`), `test_storage_cleaner_rejects_symlinks_in_is_path_safe_and_clean_target` falha com `WinError 1314` (privilégio de symlink) e `test_agent_tracer_async_context_isolation` trava em `asyncio.run(...)`.

---

## 2. Requisitos Alinhados (`grill-me_v2`)

1. **Política Fail-Closed & `Stop` Real (Nível 1 & 4)**:
   - `PreToolUse` (`pre_tool_security_guard.py`, `harness_hook.py`, `.opencode/plugins/corp-pipeline/index.js`) passa a ser **fail-closed** (`deny`) em exceção interna, JSON malformado ou timeout, preservando escape hatch explícito via variável de ambiente `CORP_HOOK_FAIL_OPEN=1`.
   - Inspecionar integralmente `edits[]` de `MultiEdit` (Claude/Codex/OpenCode) e adicionar cobertura para comandos shell no matcher onde aplicável.
   - `session_turnover_gate.py` (`Stop`) passa a **bloquear** (`decision: "block"` / código ou payload compatível com cada harness) quando `secret_scan` ou `wiring_audit(strict_reachability=True)` falharem, e a **emitir aviso estruturado visível ao agente** (via `injectSteps` / `additionalContext` / `systemMessage`, nunca descartado em `stderr`) quando houver drift entre `HEAD`/`state.md`, working tree sujo ou branch não-pushada.
2. **Verificador Anti-Teatro (`audit --reality` + `reality_audit`) (Nível 2 & 3)**:
   - Motor `RealityAuditEngine` (em `src/corporate_engineer/quality/reality_auditor.py` ou `wiring_auditor.py`) com novos DTOs `_FrozenDTO` (`RealityProbeStatus`, `RealityCheckResult`, `RealityAuditReport`, `RealityClassification`: `REAL_ENFORCED` | `DETERMINISTIC_PROXY` | `COSMETIC_OR_NOOP`).
   - Exposto na CLI via `corporate-engineer audit --reality` e como **22ª tool MCP read-only** `reality_audit` (`mutating=False`) no `CorporateEngineerMCPServer` + domínio no `ContextAwarePromptRefiner`.
   - Probes ponta a ponta sobre os payloads reais dos 4 harnesses (`Antigravity`, `OpenCode`, `Claude Code`, `Codex`) usando `subprocess` com timeout, `shell=False` e `RLock`.
3. **Endurecimento de `CapabilityWiringAuditor` & Testes Sandbox-Aware (Nível 3 & 5)**:
   - Popular `orphan_symbols` com símbolos públicos sem referência em `src/` ou `tests/`.
   - Exigir referência real ao módulo ou símbolo importado do módulo (sem falsos positivos por coincidência de nome genérico) em `CapabilityWiringAuditor`.
   - Em `tests/test_imp0031_security_and_storage.py` e `tests/test_concurrency_resilience_and_silent_errors.py`, proteger contra restrições conhecidas do sandbox Windows (`WinError 1314` com mock explícito do ponto de symlink mantendo o teste funcional real de rejeição; e validação de isolamento `ContextVar` em `AgentTracer` sem depender do loop IOCP travado por `asyncio.run` quando o probe IOCP falhar no sandbox).

---

## 3. Opções Consideradas & Decisão Arquitetural

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: `audit --reality` CLI + tool MCP read-only `reality_audit` + hooks `PreToolUse` fail-closed + `Stop` bloqueante em falha de gate | Fecha o loop de detecção automática dentro do harness, garante zero código de prateleira e entrega evidência observável em produção | Aumenta superfície para 22 tools MCP e exige atenção a falso bloqueio em erro transitório (mitigado por `CORP_HOOK_FAIL_OPEN=1`) | **Aceita** |
| **B**: Apenas CLI offline `audit --reality` sem tool MCP nem alteração nos hooks de runtime | Menor blast radius | Mantém brecha de `MultiEdit`, fail-open e `Stop` mudo em produção | Rejeitada |
| **C**: Embutir `reality` em `audit --wiring --strict` sem flag própria | Uma única flag | Mistura checagem estática AST (<1s) com execução de subprocessos multi-harness (~3–5s) | Rejeitada |

---

## 4. Consequências, Blast Radius & Rollback

- **Blast Radius**: `models.py`, `quality/{wiring_auditor,tool_security_guard,gate,__init__}.py`, `orchestrator/{hooks_runner,__init__}.py`, `mcp/server.py`, `cli/{parser,main,commands/quality}.py`, `prompt/refiner.py`, `.agents/{hooks.json,orchestration/hooks/{session_start,pre_tool_security_guard,session_turnover_gate,harness_hook,pr_link_generator}.py}`, `.opencode/plugins/corp-pipeline/index.js`, `tests/`.
- **Rollback**: Reversão limpa via `git revert` na branch `feat/IMP-0058-anti-theater-sprint-1`; escape emergencial em runtime via `CORP_HOOK_FAIL_OPEN=1` sem edição de código.
