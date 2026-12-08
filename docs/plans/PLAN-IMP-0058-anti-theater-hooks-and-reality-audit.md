# Plano Técnico (`plan_v2`) — Sprint 1 / `IMP-0058`: Hooks Multi-Harness Reais & Verificador Anti-Teatro

- **ADR Base**: [ADR-051-anti-theater-reality-audit-and-fail-closed-hooks.md](../adr/ADR-051-anti-theater-reality-audit-and-fail-closed-hooks.md)
- **Branch**: `feat/IMP-0058-anti-theater-sprint-1`
- **Risco**: `HIGH` (segurança `PreToolUse`, bloqueio `Stop`, adaptadores multi-harness e auditores)

---

## 1. Declaração do Problema & KPIs de Sucesso

O `RuntimeReachabilityAudit` comprova apenas que os hooks e ferramentas importam módulos em `src/`, mas não garante efeito real nos 4 harnesses suportados (`Antigravity`, `OpenCode`, `Claude Code`, `Codex`). Além disso, `MultiEdit` ignora `edits[]`, `PreToolUse` faz *fail-open*, `Stop` (`session_turnover_gate.py`) sempre retorna `{}`/`exit 0`, `hooks_runner.py` duplica chamadas de `Refiner`/`Dialectics`/`Advisor`, `CapabilityWiringAuditor` deixa `orphan_symbols` vazio, e 2 testes smoke falham/travam no sandbox Windows.

**KPIs de Aceitação**:
- `100%` dos payloads de segredo (`write_file`, `edit_file`, `MultiEdit`, `Bash`) bloqueados nos 4 harnesses (`REAL_ENFORCED`).
- `PreToolUse` falha fechado (`deny`) em erro interno/timeout (e respeita `CORP_HOOK_FAIL_OPEN=1`).
- `Stop` bloqueia em falha de segredo/wiring estrito e entrega aviso visível ao modelo para drift de `state.md`/git.
- `audit --reality` + MCP `reality_audit` operacionais e classificados (`REAL_ENFORCED` | `DETERMINISTIC_PROXY` | `COSMETIC_OR_NOOP`).
- `pytest -m "not slow"`, `ruff check .`, `ruff format --check .`, `mypy .`, `secret_scanner.py .`, `audit --wiring --strict` e `audit --reality` com **0 erros** neste sandbox Windows.

---

## 2. Matriz de Trade-offs de Arquitetura

| Critério | Opção A (Recomendada): Contratos Fail-Closed + `RealityAuditEngine` + MCP `reality_audit` | Opção B: Apenas testes unitários de contrato sem motor `audit --reality` |
|---|---|---|
| **Arquitetura** | Motor dedicado + DTOs `_FrozenDTO` + CLI `--reality` + MCP read-only + hooks normalizados | Suites isoladas em `tests/` |
| **Latência Estimada** | `audit --reality` ~2–4s (subprocessos harness em paralelo com `RLock`); `PreToolUse` <150ms | `audit` não cobre runtime; `pytest` apenas em CI |
| **Custo / Dependências** | Zero dependências externas (`pydantic`, `ast`, `subprocess` com `shell=False`) | Igual |
| **Complexidade Cognitiva** | Média (centraliza matriz harness × payload num único avaliador) | Baixa |
| **Tolerância a Falhas** | Alta (`PreToolUse` fail-closed + escape `CORP_HOOK_FAIL_OPEN=1` + timeout explícito) | Baixa (regressões de wiring passam silenciosamente) |

---

## 3. Contratos Formais & DTOs (`src/corporate_engineer/models.py`)

Todos herdando `_FrozenDTO` (`ConfigDict(frozen=True)`):
1. `RealityClassification(str, Enum)`: `REAL_ENFORCED`, `DETERMINISTIC_PROXY`, `COSMETIC_OR_NOOP`.
2. `RealityProbeStatus(str, Enum)`: `PASS`, `WARN`, `FAIL`.
3. `RealityCheckResult(_FrozenDTO)`: `probe_id: str`, `harness: str`, `capability: str`, `status: RealityProbeStatus`, `classification: RealityClassification`, `duration_ms: float`, `detail: str`, `evidence: dict[str, Any]`.
4. `RealityAuditReport(_FrozenDTO)`: `workspace_root: str`, `passed: bool`, `checks: list[RealityCheckResult]`, `classification_counts: dict[str, int]`, `cosmetic_capabilities: list[str]`, `duration_ms: float`, `timestamp: str`.
5. Extensão retrocompatível de `QualityAuditReport`: `reality_audit: RealityAuditReport | None = None`.

---

## 4. Modelagem de Ameaças (STRIDE) & Matriz Dialética (`dialectic` + Chaos Matrix)

A execução real da ferramenta MCP `dialectic` (`IMP-0058`, `risk_level="HIGH"`) identificou `VULN-001` (`CONCURRENCY` CRITICAL) e cobertura parcial (`1/5`, `[SELF-CERTIFICATION RISK]`). Para evitar autocertificação, cobrimos explicitamente **todos os 5 eixos STRIDE/Dialectic**:

| Eixo | Risco Identificado | Invariante Estrutural | Cenário Chaos TDD (Fase 2) |
|---|---|---|---|
| **CONCURRENCY** (`VULN-001` / `CHAOS-001`) | Probes paralelos em `RealityAuditEngine` corrompendo estado compartilhado | `threading.RLock()` + `contextvars.copy_context()` + DTOs `_FrozenDTO` | `test_chaos_001_concurrent_reality_audit_thread_safe` (8 threads paralelas sem perda/corrupção) |
| **FAULT_TOLERANCE** (`CHAOS-002`) | `PreToolUse` fail-open em crash/JSON inválido/timeout do hook | Exceção/JSON inválido/timeout retorna `deny` (exceto se `CORP_HOOK_FAIL_OPEN=1`) | `test_chaos_002_pre_tool_use_fails_closed_on_malformed_json_and_error` |
| **PRIVILEGE_MCP** (`CHAOS-003`) | `reality_audit` MCP tentando mutar arquivos ou escapar do workspace | `mutating=False` + `_resolve_safe_path` + `subprocess(..., shell=False)` | `test_chaos_003_reality_audit_mcp_readonly_and_path_confined` |
| **NETWORK_TIMEOUTS** (`CHAOS-004`) | Subprocesso de hook travado bloqueando o harness indefinidamente | Timeout explícito (`run_hook.py` e `RealityAuditEngine`) com `kill()` em `finally` | `test_chaos_004_hook_subprocess_timeout_terminates_cleanly_and_fails_closed` |
| **DATA_INTEGRITY** (`CHAOS-005`) | Bypass de `MultiEdit` (`edits[]`) ou descarte silencioso do `Stop` hook | Normalização unificada de `edits[]` + entrega `Stop` via `stdout` (`injectSteps`/`decision`) | `test_chaos_005_multiedit_secret_blocked_and_stop_hook_propagates_warnings` |

---

## 5. Estratégia de Rollback & Blast Radius

- **Blast Radius Medido (`blast_radius` MCP em `wiring_auditor.py`)**: `36` arquivos e `87` símbolos impactados diretamente/transitivamente (`__init__.py`, `mcp/server.py`, `quality/gate.py`, `cli/commands/quality.py`, `hooks_runner.py`, e `22` arquivos de teste).
- **Plano de Rollback Cirúrgico**:
  1. Em produção/sessão local imediata: definir `CORP_HOOK_FAIL_OPEN=1` caso um hook falhe por falso positivo operacional.
  2. Em código: `git revert` dos commits da branch `feat/IMP-0058-anti-theater-sprint-1` (ou descarte da branch antes do merge na `main`), preservando `657fb10`.

---

## 6. Roteiro Cirúrgico de Execução (Camada a Camada)

1. **Contratos & Modelos**: `src/corporate_engineer/models.py` (`RealityClassification`, `RealityProbeStatus`, `RealityCheckResult`, `RealityAuditReport`, campo opcional em `QualityAuditReport`).
2. **Segurança & Hooks Multi-Harness**:
   - `src/corporate_engineer/quality/tool_security_guard.py` + `.agents/orchestration/hooks/pre_tool_security_guard.py` (fail-closed + `CORP_HOOK_FAIL_OPEN=1` + `edits[]` / `MultiEdit`).
   - `.agents/orchestration/hooks/harness_hook.py` (concatenar `edits[]` em `MultiEdit`; encaminhar `stderr` ou converter `systemMessage`/`additionalContext` para `Stop`; propagar `decision: "block"` em `Stop`).
   - `.opencode/plugins/corp-pipeline/index.js` (`toHookPayload` extraindo `edits[]` de `multiedit`; `execute.before` fail-closed se `dispatch` retornar `null` sem `CORP_HOOK_FAIL_OPEN=1`; `session.idle` reagindo a bloqueio/aviso real).
   - `.agents/hooks.json` (adicionar cobertura de comando shell em `PreToolUse`, manter compatibilidade `write_file|edit_file`).
   - `.agents/orchestration/hooks/session_turnover_gate.py` (checar `state.md` sync + branch sem push + `strict_reachability=True`; retornar `decision: "block"` em falha de secret/wiring e `injectSteps` visível em drift).
   - `.agents/orchestration/hooks/session_start.py` (marcar métricas de `state.md` como snapshot textual + verificar status real leve de git/doctor cache sem afirmar falsa execução ao vivo) + `.agents/orchestration/hooks/run_hook.py` (timeout explícito no forwarding).
   - `src/corporate_engineer/orchestrator/hooks_runner.py` (evitar recomputação 3x compartilhando artefatos do `Anticipator`/`Refiner` e emitir `FallbackEvent` explícito quando `_pipeline_preview` falhar).
   - `.agents/orchestration/hooks/pr_link_generator.py` (wiring ou classificação explícita).
3. **Wiring Auditor & `RealityAuditEngine`**:
   - `src/corporate_engineer/quality/wiring_auditor.py`: popular `orphan_symbols`, endurecer `has_test` (exigir referência vinculada ao módulo ou import explícito de símbolo do módulo), e implementar `RealityAuditEngine` (ou em `quality/reality_auditor.py` exportado em `quality/__init__.py` e `__init__.py`).
   - `src/corporate_engineer/quality/gate.py`, `cli/commands/quality.py`, `cli/parser.py`, `mcp/server.py` (22ª tool `reality_audit`), `prompt/refiner.py` (domínio `"reality"` / termos anti-teatro).
4. **Testes Shift-Left TDD (`tests/`)**:
   - Nova suíte `tests/test_reality_audit_and_fail_closed_hooks.py` cobrindo `CHAOS-001`..`CHAOS-005`, os 4 harnesses, `CapabilityWiringAuditor` estrito e CLI/MCP `reality_audit`.
   - Correção limpa de `tests/test_imp0031_security_and_storage.py` (guard `WinError 1314`) e `tests/test_concurrency_resilience_and_silent_errors.py` (isolamento `ContextVar` sem depender de `asyncio.run` bloqueado por IOCP do sandbox Windows).

---

## 7. Síntese Pedagógica & Defesa Staff (`staff-mentor` — MCP `staff_brief`)

- **Camada 1 (Analogia)**: Um avião não decola apenas porque o painel tem fios ligados (`RuntimeReachabilityAudit`); é preciso o checklist pré-voo testando se apertar o botão realmente aciona o atuador (`audit --reality`).
- **Camada 2 (Deep-Dive & Macete de Produção)**: Injetar contratos na borda (normalização única de `MultiEdit`/`edits[]` e `CORP_HOOK_FAIL_OPEN=1`) evita que o código de teste passe com payloads sintéticos enquanto o harness real envia outro schema e silencia erros em `fail-open`.
- **Camada 3 (Defesa STAR)**: Adotamos Shift-Left TDD + contratos ponta a ponta multi-harness em vez de depender de auditoria apenas por `import` AST, protegendo `PreToolUse` fail-closed e `Stop` acionável com zero módulos órfãos.
