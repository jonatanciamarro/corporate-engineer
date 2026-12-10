# ADR-056: Swarm Real & MCP Hub Conectado sem Stubs (`IMP-0061`)

- **Status**: Aceito (Gate 1 aprovado em 2026-12-10)
- **Data**: 2026-12-09
- **Ticket / Melhoria**: `IMP-0061` (Sprint 3 de `PLAN-ANTI-THEATER-SPRINTS.md`)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Evidência no Código

1. **Hub MCP com handler falso (`mcp/hub.py`, `register_server` linhas 73-80)**: quando nenhum `handler` é passado, o hub registra `_default_handler` que retorna `{"status": "ok", "server": ..., "tool": ..., "args": ...}`. `call_tool()` então devolve sucesso fabricado, sem nenhum transporte conectado. `load_config()` nunca instancia cliente algum.
2. **Drift de registro (`integration-registry.md`, `state.md`)**: ambos afirmam `StdioMCPClient` em `mcp/client.py`; o arquivo real contém apenas `LocalMCPToolAdapter` e `RemoteMCPSSEClient`. O transporte stdio citado como `AVAILABLE` **não existe**.
3. **Swarm sem executor e sem escopo (`orchestrator/swarm.py`)**:
   - `SwarmCoordinator.__init__` aceita `role_executor`, mas o default é `None`; papéis centrais (`tdd-guide`, `build-error-resolver`, `refactor-cleaner`) caem em `SKIPPED` (linhas 304-311).
   - Os analisadores determinísticos (`_execute_deterministic_role`, linhas 187-285) varrem `workspace_path` inteiro e ignoram o `prompt` da sub-tarefa.
   - O hub nasce vazio (`MCPEnterpriseHub()` sem config), então `create_swarm` aloca zero ferramentas.
   - O consenso (linhas 402-422, 470-510) não distingue execução por agente de proxy estático nem expõe contagens por origem.
4. **Evidência dialética real (2026-12-09)**:
   - Via CLI atual (código pós-Sprint 2): `HARDEN_REQUIRED`, `confidence=0.2`, ataque `1/5` (CONCURRENCY VULNERABLE) e re-verificação bloqueada por hardening de template sem evidência independente.
   - Via tool MCP `dialectic`: `VERIFIED` com `confidence=0.2` — o processo MCP em execução ainda carrega código anterior ao merge da Sprint 2 (auto-certificação antiga). Evidencia por que o transporte precisa ser real e o processo recarregável.

---

## 2. Requisitos Alinhados (`grill-me_v2`)

O escopo está fechado pelo ticket `IMP-0061`; entrevista dispensada (`plan_v2`: escopo 100% definido pelo registro). Decisões:

1. **Resolução de transporte explícita no hub**: `handler` explícito > `stdio` (`command`) > `SSE` (`url`/`transport=sse`) > ponte in-process > `UNAVAILABLE`. **Nunca** registrar handler falso. `call_tool` levanta `MCPTransportUnavailableError` quando o servidor não tem transporte.
2. **`StdioMCPClient` real**: JSON-RPC 2.0 sobre `stdin`/`stdout` de subprocesso (`shell=False`), timeout, `initialize` + `tools/list` + `tools/call`, cleanup da árvore de processos em `finally`. Isso corrige o drift do registro (o cliente passa a existir de fato).
3. **Ponte in-process explícita**: `MCPEnterpriseHub.register_inprocess_server()` conecta o catálogo real do `CorporateEngineerMCPServer` ao hub sem subprocesso; o chamador constrói o servidor. Não é default: auto-invocar todo o catálogo com argumentos genéricos reprova papéis legítimos (evidência do TDD).
4. **Escopo do prompt nos analisadores**: `_resolve_prompt_scope()` extrai caminhos citados no prompt, confina-os ao workspace e os usa como alvo; se não houver caminhos, há fallback explícito para o workspace com nota no output.
5. **Proveniência de execução tipada**: `SwarmTaskResult.execution_kind` = `AGENT_EXECUTED` (role_executor), `STATIC_PROXY` (analisador determinístico) ou `SKIPPED`; `SwarmGoalReport` agrega contagens. Consenso nunca `APPROVED` com papel crítico `SKIPPED`.
6. **Timeout e encerramento**: timeout configurável (default 30s, `CORP_MCP_STDIO_TIMEOUT`) no cliente stdio; ao expirar, encerra a árvore de processos (`taskkill /T /F` no Windows) em `finally` e levanta erro tipado.
7. **Lançamento seguro do subprocesso**: `shell=False`, comando via `shlex.split`, `cwd` confinado ao workspace, ambiente herdado com overrides explícitos do config e sem log de valores de ambiente.
8. **Estratégia de testes**: fixture JSON-RPC local real para stdio, mock HTTP para SSE, servidor in-process real e Chaos Matrix (timeout/kill, resposta malformada, path traversal, 8 threads concorrentes).

> **Nota de entrevista**: `grill-me_v2` conduzido em 2026-12-10 (uma pergunta por vez). A pergunta final (estratégia de testes) ficou sem resposta; a opção recomendada foi adotada como default documentado, sujeita a ajuste no Gate 1.

---

## 3. Opções Consideradas & Decisão

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: transportes reais + escopo de prompt + proveniência tipada | Elimina o stub na origem, torna o swarm observável e conecta o catálogo MCP real | Mais superfície (hub, cliente stdio, swarm, DTOs) | **Aceita** |
| **B**: apenas marcar servidores como `UNAVAILABLE` e corrigir o consenso | Menor blast radius | Não habilita o swarm nem remove a causa (continua sem transporte) | Rejeitada |
| **C**: adotar SDK MCP externo para os transportes | Menos código próprio | Nova dependência, offline quebrado, superfície de supply chain | Rejeitada |

---

## 4. Decisão & Contratos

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
    # campos existentes...
    transport_kinds: dict[str, str] = Field(default_factory=dict)
    unavailable_servers: list[str] = Field(default_factory=list)


class SwarmTaskResult(_FrozenDTO):
    # campos existentes...
    execution_kind: SwarmExecutionKind = SwarmExecutionKind.STATIC_PROXY


class SwarmGoalReport(_FrozenDTO):
    # campos existentes...
    agent_executed_tasks: int = 0
    static_proxy_tasks: int = 0
```

`StdioMCPClient` exposto em `mcp/__init__.py` e no topo do pacote.

---

## 5. Consequências, Blast Radius & Rollback

- **Positivas**: o hub deixa de mentir, o swarm pode usar ferramentas reais sob demanda explícita e cada resultado carrega sua origem; o escopo do prompt evita varreduras cegas.
- **Negativas / Riscos**: subprocessos stdio podem vazar se o cleanup falhar (mitigado por `finally` + `taskkill /T /F` no Windows) e o escopo por prompt pode ser vazio (fallback explícito). Latência adicional do handshake: mitigada por cache por servidor.
- **Blast Radius**: `mcp/hub.py`, `mcp/client.py`, `mcp/__init__.py`, `orchestrator/swarm.py`, `models.py`, `cli/commands/orchestrator.py`, `mcp/server.py`, `prompt/refiner.py`, `tests/`.
- **Rollback**: `git revert` dos commits da branch `feat/IMP-0061-swarm-real-mcp-hub`; no runtime, injetar `hub`/`role_executor` explícitos mantém o comportamento anterior sem editar código.

---

## 6. Follow-ups

- Recarregar o servidor MCP após o merge (o processo atual ainda serve código antigo).
- Reavaliar `StdioMCPClient` com servidores MCP externos reais em CI (hoje: fixture local).

## 7. Referências

- `docs/plans/PLAN-ANTI-THEATER-SPRINTS.md` (Sprint 3)
- `docs/plans/PLAN-IMP-0061-swarm-real-mcp-hub.md`
- `ADR-028` (MCP Hub), `ADR-034` (SSE real e executores plugáveis)
