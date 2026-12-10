# Plano Técnico (`plan_v2`) — Sprint 3 / `IMP-0061`: Swarm Real & MCP Hub Conectado sem Stubs

- **ADR Base**: [ADR-056-swarm-real-mcp-hub-and-stdio-transport.md](../adr/ADR-056-swarm-real-mcp-hub-and-stdio-transport.md)
- **Branch**: `feat/IMP-0061-swarm-real-mcp-hub`
- **Risco**: `HIGH` (subprocesso stdio, escopo de varredura e consenso de enxame)

---

## 1. Declaração do Problema & KPIs de Sucesso

O `MCPEnterpriseHub` fabrica sucesso (`_default_handler` → `{"status": "ok"}`), o `SwarmCoordinator` ignora o escopo do prompt e não distingue execução real de proxy estático, e o cliente stdio citado nos registros não existe. O objetivo é tornar a conexão e a execução observáveis, reais e confinadas.

**KPIs de Aceitação**:
- `call_tool` em servidor sem transporte levanta erro explícito em **100%** dos casos (nunca `{"status": "ok"}`).
- `StdioMCPClient` completa `initialize` + `tools/list` + `tools/call` contra fixture JSON-RPC local; timeout encerra o processo filho sem órfãos.
- Servidor com `url`/`transport=sse` usa `RemoteMCPSSEClient`; com servidor in-process expõe o catálogo real.
- Varredura escopada: segredo **fora** do escopo citado no prompt não é reportado; **dentro** é reportado.
- Consenso expõe `AGENT_EXECUTED` / `STATIC_PROXY` / `SKIPPED` e nunca aprova com papel crítico ignorado.
- Suíte smoke, Ruff, Mypy, secret scan e `audit --wiring --strict` com **0 erros**.

---

## 2. Matriz de Trade-offs de Arquitetura

| Critério | Opção A (Recomendada): transportes reais + escopo + proveniência | Opção B: só marcar UNAVAILABLE | Opção C: SDK MCP externo |
|---|---|---|---|
| **Arquitetura** | Cliente stdio próprio + ponte in-process + DTOs tipados | Ajuste pontual no hub e consenso | Delegação ao SDK |
| **Latência Estimada** | Média no primeiro handshake; cache depois | Nula | Baixa |
| **Custo / Dependências** | Zero dependência nova | Zero | Nova dependência + supply chain |
| **Complexidade Cognitiva** | Média-alta (mais superfícies, porém isoladas) | Baixa | Média |
| **Tolerância a Falhas** | Alta (`finally` + timeout + erro explícito) | Média (não há transporte) | Média (depende do SDK) |
| **Observabilidade** | Alta (proveniência por tarefa e transporte por servidor) | Baixa | Média |

---

## 3. Contratos Formais & DTOs (`src/corporate_engineer/models.py`)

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

Erros explícitos: `MCPTransportUnavailableError(RuntimeError)` em `mcp/hub.py` e `MCPProtocolError(RuntimeError)` em `mcp/client.py`.

---

## 4. Modelagem de Ameaças (STRIDE) & Chaos Matrix

| Eixo STRIDE | Risco | Invariante | Cenário Chaos TDD |
|---|---|---|---|
| **Spoofing** | Handler stub finge servidor conectado | Toda entrada em `handlers` tem transporte real ou é `UNAVAILABLE` | `test_chaos_hub_never_registers_fake_handler` |
| **Tampering** | Resposta stdio corrompida aceita como válida | Validação JSON-RPC (`jsonrpc=2.0`, `id` casa, `result`/`error`) | `test_chaos_stdio_rejects_malformed_response` |
| **Repudiation** | Resultado do swarm sem origem | `execution_kind` obrigatório em cada tarefa | `test_chaos_consensus_reports_execution_provenance` |
| **Information Disclosure** | Varredura cega expõe segredo fora do escopo | Escopo confinado ao workspace e ao prompt | `test_chaos_scoped_scan_ignores_out_of_scope_secret` |
| **Denial of Service** | Subprocesso stdio trava o swarm | Timeout + kill da árvore em `finally` | `test_chaos_stdio_timeout_kills_child` |
| **Elevation of Privilege** | `shell=True`/path traversal no transporte | `shell=False`, `shlex.split`, confinamento de path | `test_chaos_stdio_uses_shell_false_and_confined_cwd` |

**Chaos Matrix obrigatória**: concorrência do hub sob `RLock` (8 threads), timeout de subprocesso, resposta JSON-RPC malformada, escopo de prompt vazio e consenso com papel `SKIPPED`.

---

## 5. Estratégia de Rollback & Blast Radius

- **Blast Radius**: `mcp/{hub,client,__init__}.py`, `orchestrator/swarm.py`, `models.py`, `cli/commands/orchestrator.py`, `mcp/server.py`, `prompt/refiner.py`, `tests/`.
- **Rollback**: `git revert` dos commits da branch; em runtime, `SwarmCoordinator(hub=..., role_executor=...)` explícitos reproduzem o comportamento anterior sem edição.
- **Compatibilidade**: campos novos com default; servidores sem transporte passam a falhar (mudança intencional e documentada).

---

## 6. Roteiro Cirúrgico de Execução

1. **Contratos** (`models.py`): `MCPTransportKind`, `SwarmExecutionKind` + campos com default; exports.
2. **Transporte stdio** (`mcp/client.py`): `StdioMCPClient` (spawn `shell=False`, handshake `initialize`, `list_tools`, `call_tool`, timeout, cleanup `finally`, `taskkill /T /F` no Windows); `MCPProtocolError`.
3. **Hub** (`mcp/hub.py`): resolução `handler > stdio > SSE > in-process > UNAVAILABLE`; remover `_default_handler`; `register_inprocess_server()`; `MCPTransportUnavailableError`; `get_status()` com transporte e indisponíveis.
4. **Swarm** (`orchestrator/swarm.py`): `_resolve_prompt_scope()`; analisadores escopados; `execution_kind` e agregação; consenso com proveniência; ponte in-process explícita via `with_inprocess_catalog()`.
5. **6 Elos**: exports (`mcp/__init__.py`, `orchestrator/__init__.py`, `__init__.py`), CLI `swarm` (flag de escopo/transparência), MCP `swarm_consensus` (payload com contagens), domínio no `ContextAwarePromptRefiner`, testes de wiring.
6. **TDD** (`tests/test_swarm_real_hub_and_stdio_transport.py`): hub sem stub, stdio round-trip/timeout/malformado, SSE/in-process, escopo por prompt, proveniência do consenso e concorrência.

---

## 7. Síntese Pedagógica & Defesa Staff (`staff-mentor`)

- **Camada 1 (Analogia)**: um painel que acende "OK" sem fio ligado é pior que painel apagado. O hub atual é esse painel: o botão responde, mas nada acontece do outro lado.
- **Camada 2 (Deep-Dive)**: a correção combina três invariantes: transporte resolvido na borda (sem stub), escopo explícito (não varrer o mundo) e proveniência tipada (saber se foi agente, proxy ou pulo). Em conjunto, elas tornam o enxame auditável.
- **Camada 3 (Defesa STAR)**: Situação: consenso aprovado com papéis ignorados e hub retornando `ok` fabricado. Ação: transportes reais, escopo confinado, `execution_kind` e consenso que rejeita `SKIPPED`. Resultado: execução observável, testada com caos e sem dependências externas.
