# PLAN-IMP-0126 — Contract-Driven Externo (MCP + Hooks)

> **Status**: `AWAITING_GATE_1` · **Risco**: MEDIUM · **RequestFeedback**: true · **UserFacing**: true
> **Protocolo**: Fase 0 (refiner=`mcp`, `sysinit` READY 7/7, advisor GATE_1=`CONFIRM`) → `grill-me_v2` literal (5 níveis) → ADR-070 → este `plan_v2` → dialética → Gate 1.

## 1. Declaração do Problema & Drivers de Negócio

Ticket: `IMP-0126`. O contrato externo (schema das 27 tools MCP + forma dos 5 hooks vivos) não é verificado contra o que consumidores declaram; `audit --wiring` prova fiação, não shape. Sucesso: mutação deliberada de campo/tool/hook capturada por FAIL determinístico na suíte padrão; atualização intencional exige manifesto no mesmo PR.

Decisões grill-me (ADR-070): MCP tools + 5 hooks; manifesto consumidor versionado; cobertura bidirecional; invariantes estruturais (sem comando shell completo); `tests/contracts/` + fail-closed.

## 2. Matriz de Trade-offs de Arquitetura

| Critério | A (recomendada): manifesto consumidor + teste bidirecional | B: snapshot auto-gerado | C: Pact/lib |
|---|---|---|---|
| Arquitetura | JSON versionado + teste pytest puro | snapshot gerado pelo teste | framework externo |
| Latência | ms (leitura local) | ms | maior (setup) |
| Custo/complexidade | baixo, sem dep | baixo mas teatro | dep + curva |
| Tolerância a falhas | fail-closed, diff claro | pode mascarar quebra (auto-update) | robusto porém pesado |
| Reversibilidade | 2-way door (remover 2 arquivos) | 2-way | lock-in leve |
| Superfície de falha | só teste/fixture | teste | dep+teste |

## 3. Contratos Formais & DTOs (Shift-Left)

Sem DTO `src/` novo (reusa `MCPServerToolSpec`/`list_tools()` existentes).

Manifesto `tests/contracts/mcp_consumer_contract.json` (v1):
- `tools`: mapa `name -> {mutating: bool, required: [...], properties: {k: {type}}}` para as 27 tools (invariantes que o consumidor/harness depende; subconjunto estável do `inputSchema`).
- `hooks`: `{event -> [{matcher?, type, timeout, handler}]}` para `SessionStart, PreInvocation, PreToolUse, PostToolUse, Stop` (handler = nome após `run_hook.py`).
- `meta`: `{version, tools_count: 27, hooks_count: 5}`.

Teste `tests/test_mcp_hooks_consumer_contract.py`:
- carrega manifesto (FAIL se ausente/malformado);
- compara `CorporateEngineerMCPServer().list_tools()` contra `tools` (nome, mutating, required, props-chave) — bidirecional (sem órfão de nenhum lado);
- compara `.agents/hooks.json` contra `hooks` (evento, matcher, type, timeout, handler extraído) — bidirecional;
- asserta contagens 27/5.

## 4. Modelagem de Ameaças, Red Team & Transcendência (STRIDE / Dialectic)

- **Spoofing**: n/a (teste local read-only).
- **Tampering**: manifesto versionado em git; mudança exige PR revisável.
- **Repudiation**: diff do manifesto no PR evidencia a mudança de contrato.
- **Information Disclosure**: manifesto sem segredos/caminhos absolutos/comando completo (N4); teste só lê workspace.
- **DoS**: leitura de 2 arquivos locais, sem rede/subprocesso.
- **Elevation of Privilege**: sem mutação, sem tool nova, sem hook novo.

Dialética (MEDIUM) antes do Gate 1. Chaos Matrix TDD: (i) tool removida/renomeada → FAIL; (ii) required prop removida → FAIL; (iii) hook evento ausente/handler trocado → FAIL; (iv) manifesto ausente → FAIL (fail-closed); (v) tool/hook novo não declarado → FAIL (bidirecional).

## 5. Estratégia de Rollback & Blast Radius

- **Blast radius**: zero em `src/`; apenas `tests/contracts/` + `tests/test_mcp_hooks_consumer_contract.py` (e o manifesto). Risco de CI vermelho quando contrato mudar intencionalmente até manifesto ser atualizado — comportamento desejado.
- **Rollback**: remover manifesto + teste.

## 6. Roteiro Cirúrgico de Execução

1. **Fase 2 (RED)**: escrever teste que carrega manifesto inexistente → FAIL fail-closed; depois manifesto incompleto proposital? (não necessário: ausência já é RED). Teste cobre as 5 asserções.
2. **Fase 3 (GREEN)**: criar `tests/contracts/mcp_consumer_contract.json` refletindo contrato real atual (27 tools / 5 hooks) + fazer teste passar.
3. **Fase 4**: ruff/mypy/secrets + `audit --wiring --strict` + suíte.
4. **Gate 2 → entrega**: PR + CI + merge + turnover.

## 7. Síntese Pedagógica & Defesa Staff (`staff-mentor`)

- **Analogia**: tomada e plugue — `audit --wiring` prova que o fio está puxado; o contrato de consumidor prova que o plugue (schema/args/eventos) ainda encaixa na tomada do cliente.
- **Macete**: bidirecionalidade é o anti-teatro — um snapshot que só espelha o código aceita qualquer drift; exigir que "todo registrado esteja declarado" força a decisão consciente no PR.
- **Defesa STAR**: situação — quebra de schema MCP/hook só aparecia em runtime; ação — manifesto consumidor versionado + teste fail-closed bidirecional; resultado — drift vira RED no pre-flight. Pergunta venenosa: "isso não vira snapshot que o dev atualiza às cegas?" — resposta: a bidirecionalidade + revisão do diff do manifesto no PR obriga intenção explícita; e o teste não é gerado do código.