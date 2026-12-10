# PR-CORP-061 -- feat(mcp,swarm): IMP-0061 -- Swarm Real & MCP Hub Conectado sem Stubs (ADR-056)

> **Branch**: `feat/IMP-0061-swarm-real-mcp-hub`
> **Base**: `main` (`1521ef8`, pós-merge `PR #69`)
> **ADR**: `docs/adr/ADR-056-swarm-real-mcp-hub-and-stdio-transport.md`
> **Plano**: `docs/plans/PLAN-IMP-0061-swarm-real-mcp-hub.md`
> **Data**: `2026-12-09`
> **Pre-Flight**: `APPROVED (smoke 481 passed / 223 slow deselected | Ruff 0 [281] | Mypy 0 [151] | Secrets 0 | audit --reality PASS | audit --wiring --strict PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0061` |
| Categoria | `ARCHITECTURE` / `CAPABILITY` / `RELIABILITY` |
| Título | Swarm Real & MCP Hub Conectado sem Stubs (Sprint 3) |
| ADR | `ADR-056` |
| Branch | `feat/IMP-0061-swarm-real-mcp-hub` |
| Risco | `HIGH` (subprocesso stdio, escopo de varredura e consenso de enxame) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Smoke (`pytest -m "not slow"`) | PASS | `481 passed, 223 deselected in 66.73s` |
| Ruff check / format | PASS | `All checks passed!` / `281 files already formatted` |
| Mypy | PASS | `0 issues` em `151` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Reality Audit | PASS | `6 REAL_ENFORCED` + `1 DETERMINISTIC_PROXY` |
| Wiring / Reachability | PASS | `audit --wiring --strict --test-marker "not slow"` PASS |

## 3. Resumo das Mudanças

1. **`StdioMCPClient` real (`mcp/client.py`)**:
   - JSON-RPC 2.0 sobre `stdin`/`stdout` de subprocesso com `shell=False` e `shlex.split` (caminho absoluto Windows preservado).
   - Handshake `initialize` + `notifications/initialized`, `ping`, `tools/list`, `tools/call` e validação estrita (`jsonrpc=2.0`, `id` casado, `error` tipado).
   - Timeout configurável, thread leitora isolada e encerramento idempotente da árvore de processos (`taskkill /T /F` no Windows) em `finally`.
   - `MCPProtocolError` para resposta malformada, id divergente ou timeout.
2. **Hub sem stub (`mcp/hub.py`)**:
   - Resolução explícita `handler > stdio (command) > SSE (url/transport=sse) > in-process > UNAVAILABLE`, com `MCPTransportUnavailableError` quando não há transporte.
   - Removido o `_default_handler` que fabricava `{"status": "ok"}`; `get_status()` expõe `transport_kinds` e `unavailable_servers`.
   - Ponte in-process `register_inprocess_server()` conecta o catálogo real do `CorporateEngineerMCPServer`.
3. **Swarm escopado e observável (`orchestrator/swarm.py`)**:
   - `_resolve_prompt_scope()` extrai paths do prompt, confina ao workspace e declara fallback explícito quando não há paths.
   - Analisadores `security-reviewer`, `code-reviewer`/`python-reviewer`, `rag-pipeline-reviewer` e `architect` respeitam o escopo.
   - `execution_kind` (`AGENT_EXECUTED` | `STATIC_PROXY` | `SKIPPED`) por tarefa e contagens agregadas no consenso; consenso nunca `APPROVED` com papel ignorado.
   - Ponte in-process explícita via `SwarmCoordinator.with_inprocess_catalog()` (auto-invocar o catálogo inteiro reprovava papéis legítimos).
4. **Contratos (`models.py`)**: `MCPTransportKind`, `SwarmExecutionKind`, extensões retrocompatíveis em `MCPHubStatus`, `SwarmTaskResult` e `SwarmGoalReport`.
5. **Exports (`mcp/__init__.py`)**: `StdioMCPClient`, `MCPProtocolError`, `MCPTransportUnavailableError`.

## 4. Contratos (retrocompatíveis)

```python
class MCPTransportKind(str, Enum):
    STDIO = "STDIO"
    SSE = "SSE"
    IN_PROCESS = "IN_PROCESS"
    UNAVAILABLE = "UNAVAILABLE"


class SwarmExecutionKind(str, Enum):
    AGENT_EXECUTED = "AGENT_EXECUTED"
    STATIC_PROXY = "STATIC_PROXY"
    SKIPPED = "SKIPPED"


class MCPHubStatus(_FrozenDTO):
    # campos existentes preservados...
    transport_kinds: dict[str, str] = Field(default_factory=dict)
    unavailable_servers: list[str] = Field(default_factory=list)


class SwarmTaskResult(_FrozenDTO):
    # campos existentes preservados...
    execution_kind: SwarmExecutionKind = SwarmExecutionKind.STATIC_PROXY


class SwarmGoalReport(_FrozenDTO):
    # campos existentes preservados...
    agent_executed_tasks: int = 0
    static_proxy_tasks: int = 0
```

## 5. Evidências de Teste (Fases 2 & 3 - Shift-Left TDD)

- [x] **RED**: `ImportError` de `StdioMCPClient`/`MCPProtocolError` e falhas de contrato antes da implementação (`13` cenários planejados).
- [x] **GREEN**: `13 passed` em `tests/test_swarm_real_hub_and_stdio_transport.py`; `80 passed` nas suítes MCP/Swarm; `481 passed` na regressão smoke.
- **Chaos Matrix**: hub nunca registra handler falso; round-trip stdio; timeout mata o filho; resposta malformada rejeitada; SSE resolvido; ponte in-process; escopo de prompt (segredo fora ignorado, dentro detectado); fallback declarado; proveniência `STATIC_PROXY`/`SKIPPED`/`AGENT_EXECUTED`; 8 chamadas concorrentes.

## 6. Plano de Rollback & Contingência

- **Código**: `git revert` do commit `c6c28e2` (ou da branch) antes do merge; base preservada em `1521ef8`.
- **Runtime**: injetar `hub`/`role_executor` explícitos reproduz o comportamento anterior sem editar código; `CORP_MCP_STDIO_TIMEOUT` controla o timeout do transporte stdio.
- **Migrações / banco**: N/A.

## 7. Checklist de Merge

- [x] ADR-056 e plano Sprint 3 versionados
- [x] TDD RED → GREEN com Chaos Matrix
- [x] Pre-Flight completo (pytest, ruff, mypy, secrets, reality audit, wiring estrito)
- [x] `state.md` e backlog atualizados (`IMP-0061` → `IMPLEMENTED`)
- [ ] Push da branch
- [ ] PR aberto / revisão
