# PR-CORP-058 -- feat(hooks,quality,mcp): IMP-0058 -- Sprint 1 Anti-Teatro: Hooks Multi-Harness Reais & Verificador `audit --reality` (ADR-051)

> **Branch**: `feat/IMP-0058-anti-theater-sprint-1`
> **Base**: `main` (`657fb10`, pós-merge `PR #62`)
> **ADR**: `docs/adr/ADR-051-anti-theater-reality-audit-and-fail-closed-hooks.md`
> **Plano**: `docs/plans/PLAN-IMP-0058-anti-theater-hooks-and-reality-audit.md`
> **Data**: `2026-12-09`
> **Pre-Flight**: `APPROVED (smoke 433 passed / 211 slow deselected | Ruff 0 [266] | Mypy 0 [145] | Secrets 0 | audit --wiring --strict PASS | audit --reality PASS [6 REAL_ENFORCED + 1 DETERMINISTIC_PROXY])`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0058` |
| Categoria | `QUALITY` / `RELIABILITY` / `GOVERNANCE` |
| Título | Anti-Theater Reality Audit & Verificador Automático de Contrato Harness-Handler (Sprint 1) |
| ADR | `ADR-051` |
| Branch | `feat/IMP-0058-anti-theater-sprint-1` |
| Risco | `HIGH` (segurança `PreToolUse`, bloqueio `Stop`, adaptadores multi-harness) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Smoke (`pytest -m "not slow"`) | PASS | `433 passed, 211 deselected in 79.16s` |
| Ruff check / format | PASS | `All checks passed!` / `266 files already formatted` |
| Mypy | PASS | `0 issues` em `145` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | `audit --wiring --strict --test-marker "not slow"` PASS |
| Reality Audit | PASS | `audit --reality`: `6 REAL_ENFORCED` + `1 DETERMINISTIC_PROXY` |

## 3. Resumo das Mudanças

1. **Verificador Anti-Teatro (`quality/reality_auditor.py`, `models.py`, `cli/commands/quality.py`, `mcp/server.py`)**:
   - `RealityAuditEngine` classifica capacidades em `REAL_ENFORCED` | `DETERMINISTIC_PROXY` | `COSMETIC_OR_NOOP` exercitando contratos reais: payloads de segredo (`write_file`, `edit_file`, `MultiEdit`, `bash`), veredito bloqueante do `Stop` e despacho de hooks nos 4 harnesses (`Antigravity`, `OpenCode`, `Claude Code`, `Codex`).
   - DTOs `_FrozenDTO` (`RealityClassification`, `RealityProbeStatus`, `RealityCheckResult`, `RealityAuditReport`) e campo opcional `QualityAuditReport.reality_audit`.
   - Superfícies: CLI `audit --reality` e tool MCP read-only `reality_audit` (`mutating=False`, path confinado).
2. **`PreToolUse` Fail-Closed & Normalização (`quality/tool_security_guard.py`, `hooks/pre_tool_security_guard.py`, `hooks/harness_hook.py`, `.opencode/plugins/corp-pipeline/index.js`, `.agents/hooks.json`)**:
   - JSON malformado ou erro interno agora **negam** (`deny`), preservando o escape hatch explícito `CORP_HOOK_FAIL_OPEN=1`.
   - `MultiEdit` (`edits[]`) concatenado no plugin OpenCode e no adaptador Claude/Codex antes do guard.
   - Cobertura de shell (`run_command|bash`) no `PreToolUse` do `hooks.json` e no catálogo de tools do plugin.
3. **`Stop` Acionável (`hooks/session_turnover_gate.py`, `harness_hook.py`, plugin OpenCode)**:
   - Verifica sync de `state.md`, working tree sujo, commits sem push e wiring estrito (`strict_reachability=True`); `decision: "block"` em falha de segredo/wiring e `injectSteps` em drift.
   - No OpenCode o veredito é retido e injetado no próximo prompt (`pendingStopContext`) em vez de descartado.
4. **Higiene `SessionStart` / `PreInvocation` (`session_start.py`, `hooks_runner.py`, `run_hook.py`)**:
   - Métricas do `state.md` rotuladas como snapshot; deduplicação de `Refiner`/`_pipeline_preview`; timeout de forwarding de subprocesso (`CORP_HOOK_TIMEOUT_SECONDS`, 60s) com falha fechada em `TimeoutExpired`.
   - `pr_link_generator.py` classificado explicitamente como ferramenta offline no `.agents/workflows/pipeline.md`.
5. **Wiring Auditor Rigoroso (`quality/wiring_auditor.py`)**: `orphan_symbols` populado e `has_test` exige referência real vinculada ao módulo (não mera menção AST).
6. **Compatibilidade Sandbox Windows (`tests/`)**: guard explícito para `WinError 1314` (symlink sem privilégio) e isolamento de `ContextVar` sem depender de `asyncio.run` bloqueado pelo IOCP do sandbox.

## 4. Contratos e DTOs (Fase 1)

```python
class RealityClassification(str, Enum):
    REAL_ENFORCED = "REAL_ENFORCED"
    DETERMINISTIC_PROXY = "DETERMINISTIC_PROXY"
    COSMETIC_OR_NOOP = "COSMETIC_OR_NOOP"


class RealityCheckResult(_FrozenDTO):
    probe_id: str
    harness: str
    capability: str
    status: RealityProbeStatus
    classification: RealityClassification
    duration_ms: float
    detail: str
    evidence: dict[str, Any]


class RealityAuditReport(_FrozenDTO):
    workspace_root: str
    passed: bool
    checks: list[RealityCheckResult]
    classification_counts: dict[str, int]
    cosmetic_capabilities: list[str]
    duration_ms: float
    timestamp: str
```

## 5. Evidências de Teste (Fases 2 & 3 - Shift-Left TDD)

- [x] **Certificação RED**: `CHAOS-002..005` e travas de paridade escritos e falhando antes da implementação (`4 failed, 18 passed`).
- [x] **Certificação GREEN**: implementação cirúrgica, `54 passed` nos arquivos focados e `433 passed` na regressão smoke.
- **Matriz de caos**: `CHAOS-001` (auditoria concorrente 8 threads), `CHAOS-002` (`PreToolUse` fail-closed em JSON inválido/erro), `CHAOS-003` (`reality_audit` read-only e path-confinado), `CHAOS-004` (timeout de hook/subprocesso termina e falha fechado), `CHAOS-005` (`MultiEdit` com segredo bloqueado + `Stop` propagando avisos).
- **Arquivos**: `tests/test_reality_audit_and_fail_closed_hooks.py`, `tests/test_opencode_wiring.py`, `tests/test_harness_adapters.py`, `tests/test_mcp_runtime_tools.py`.

## 6. Plano de Rollback & Contingência

- **Runtime imediato**: definir `CORP_HOOK_FAIL_OPEN=1` caso um hook bloqueie por falso positivo operacional.
- **Código**: `git revert` dos commits da branch antes do merge (base preservada em `657fb10`).
- **Migrações / banco**: N/A (ferramenta de desenvolvimento, sem estado persistente além de `.checkpoints` locais).

## 7. Checklist de Merge

- [x] ADR-051 e plano Sprint 1 versionados
- [x] TDD RED → GREEN com Chaos Matrix
- [x] Pre-Flight (pytest, ruff, mypy, secrets, wiring estrito, reality audit)
- [x] `state.md` e backlog atualizados
- [ ] Push da branch (`git push -u origin feat/IMP-0058-anti-theater-sprint-1`)
- [ ] PR aberto / revisão
