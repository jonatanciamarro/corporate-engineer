# ADR-064: Executor LLM do Swarm via Servidor Local do OpenCode (`IMP-0078`)

- **Status**: Aceito (2026-12-13) -- implementação na branch `feat/IMP-0078-swarm-llm-opencode-gates`
- **Data**: 2026-12-13
- **Ticket / Melhoria**: `IMP-0078` (supersede `IMP-0053`, cliente LLM Coarena aguardando aprovação desde 2026-12-03)
- **Autores**: Corp-Pipeline Master Orchestrator (decisões de Gate 1 registradas com o usuário)

---

## 1. Contexto & Evidência

O `SwarmCoordinator` (`IMP-0016`/`IMP-0038`/`IMP-0061`/`IMP-0067`) já era plugável
via `RoleExecutor` e já disparava automaticamente nos Gates 1/2, via MCP
`swarm_consensus` e via CLI `swarm` -- mas sempre com analisadores
determinísticos (`STATIC_PROXY`): faltava uma LLM produzindo os pareceres.
O `IMP-0053` (cliente tipado para a API Coarena configurada em `.env` em
2026-12-03) aguardava aprovação havia 10 dias.

Gate 1 (2026-12-13) fixou as decisões com o usuário: **automático nos Gates
1/2**, **fallback determinístico rotulado** em caso de falha da LLM e
**veredito estruturado `APPROVED`/`REJECTED`**, com modelo default da família
DeepSeek V4.1 Flash. O usuário esclareceu que usa o **plano free** do OpenCode
(SubQ Savant 1.4 Free, Muse Ember 1.1 Free, DeepSeek V4.1 Flash Free) e perguntou
se "apenas a chave" bastaria.

Sondas executadas contra o servidor local (OpenCode v2.5.1, serviço em
`127.0.0.1:28894` via `opencode api get /api/info`):

1. Schema real de `POST /api/experimental/generate/text` (OpenAPI do servidor):
   request `{"prompt": string, "model": Model.Ref | null}`, `Model.Ref =
   {id, providerID, variant?}`; response `{"data": {"text": string}}`.
   Stateless: "nothing is stored".
2. Chamada direta à Inference API (`https://opencode.ai/inference/...` com
   `Authorization: Bearer $OPENCODE_API_KEY`) **não serve para o plano free**:
   modelos free-tier só respondem dentro do OpenCode; outros clientes recebem
   HTTP 403 mesmo com chave válida (docs Console/Harnesses). Para Go, ainda
   seriam exigidos `User-Agent` próprio e header `x-opencode-session`.
3. Via servidor local, `muse-ember-1.1-free` e `subq-savant-1.4-free` resolvem
   (HTTP 429 `rate_limit` -- quota free compartilhada esgotada no momento da
   sonda, `retryAfterMs` ~65 min) e `deepseek-v4.1-flash-free` **só resolve com
   `variant: "low"`** (sem variant: `ModelNotFoundError`; com variant: 429 de
   quota). Ou seja: o transporte foi provado mecanicamente até o provedor; o
   sucesso de conteúdo depende da janela de quota free.

## 2. Opções Consideradas

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: servidor local via `opencode api post /api/experimental/generate/text` | Modelos free funcionam; zero credencial no processo Python (o servidor tem a conta); `shell=False`; transporte injetável em teste | Depende do binário/serviço local (descoberta com fallback); quota free é compartilhada com a sessão do harness | **Aceita** |
| B: Inference API direta com `OPENCODE_API_KEY` | Simples, igual à Coarena | Free retorna 403 fora do OpenCode; Go exige session header + UA; chave no `.env` | Rejeitada para o plano atual (fica como evolução natural se houver Go/pago) |
| C: Coarena direta (`.env` existente, `IMP-0053` original) | Já validada em 2026-12-03; funciona fora do harness | Provedor externo não é o harness; o pedido era o harness usar o swarm; modelo `deepseek-v4-1-flash-1017` é outro catálogo | Rejeitada (superseded por este ADR) |
| D: subagentes nativos do harness como executores | Sem rede nova | Hooks/MCP são subprocessos Python: não alcançam a tool de subagente do harness; quebraria CLI/Gates fora do chat | Rejeitada |

## 3. Decisão

1. **Transporte**: subprocesso `shell=False` para o CLI do servidor
   (`opencode api post /api/experimental/generate/text --data <json>`), com
   descoberta em cadeia: `CORP_OPENCODE_BIN` -> `shutil.which("opencode"|"opencode-cli")`
   -> `%LOCALAPPDATA%\Programs\ai.opencode.desktop\resources\opencode-cli.exe`
   (Windows) -> `~/.opencode/bin/opencode`. Timeout por chamada via
   `CORP_SWARM_LLM_TIMEOUT_S` (default 30 s, clamp 5..120 s).
2. **Modelo**: default `opencode/deepseek-v4.1-flash-free#low` (a variant é
   obrigatória para esse modelo, §1.3), sobrescrevível por `CORP_SWARM_MODEL`.
3. **Ativação**: automática **nos Gates 1/2** quando dentro da sessão do
   harness (`OPENCODE_SESSION_ID` presente -- herdada pelos subprocessos de
   hooks/MCP/CLI lançados pelo harness), nunca sob pytest
   (`PYTEST_CURRENT_TEST` presente força desligado). `CORP_SWARM_LLM=1` força,
   `=off` mata. MCP `swarm_consensus`: `use_llm=true` força, `false` desliga,
   ausente segue a auto-detecção. CLI `swarm --llm/--no-llm` idem. O
   `PreInvocation` **não** roda swarm (decisão de Gate 1: sem latência/custo
   por mensagem; o preview `PIPE:` continua read-only e determinístico).
4. **Protocolo de marcadores** (consumido por `SwarmCoordinator.dispatch_task`,
   retrocompatível com executores legados sem marcador = `AGENT_EXECUTED`):
   `LLM:APPROVED:...` (sucesso), `LLM:REJECTED:...` (tarefa falha com a
   justificativa no `error`), `FALLBACK_DETERMINISTIC:OK|FAIL:...` (resultado
   do analisador determinístico rotulado `STATIC_PROXY`, com `FallbackEvent`).
5. **Veto determinístico**: um `APPROVED` da LLM nunca derruba uma falha dura
   determinística (segredo detectado, wiring reprovado etc.) -- vira
   `LLM:REJECTED` com o veto declarado no output. A LLM julga a evidência;
   não a substitui.
6. **Egress seguro**: o prompt de saída é montado com contrato do papel
   (<=1200 chars), target (<=800), evidência determinística (<=800) e tool
   records (<=800), tudo redigido pelos padrões do `CanonicalSecretScanner`
   antes de sair do processo. Nenhuma chave é lida, pedida ou armazenada.

## 4. Consequências, Blast Radius & Rollback

- **Positivas**: Gates 1/2 com pareceres LLM reais dentro do harness, sem
  credencial nova e sem custo fora da quota free já usada pela sessão;
  proveniência honesta por tarefa (`AGENT_EXECUTED` vs `STATIC_PROXY`) no
  relatório do swarm e no resumo do gate (`swarm_outcome`).
- **Negativas / Riscos**: (a) quota free é compartilhada com a sessão do
  harness -- em 429, o gate degrada para determinístico rotulado (nunca
  trava); (b) `generate/text` é API experimental do servidor V2 -- mudança de
  schema quebra o transporte e cai no fallback até correção; (c) cada gate
  paga até 3 chamadas paralelas (limitadas pelo timeout configurado).
- **Blast Radius**: `orchestrator/swarm_llm.py` (novo), `swarm.py` (dispatch +
  `llm_gate_executor`), `graph.py` (gate), `mcp/tool_handlers.py` +
  `tool_specs.py` (`use_llm`), `cli/commands/orchestrator.py` (`--llm`),
  `models/orchestration.py` (`SwarmLLMSettings`, `SwarmLLMVerdict`),
  `prompt/refiner.py` (domínio orchestrator). Código legado sem marcador não
  muda de comportamento.
- **Rollback**: `CORP_SWARM_LLM=off` desliga em runtime sem deploy; remoção
  total = reverter o PR (o executor é aditivo e o caminho determinístico
  permanece intacto).

## 5. Follow-ups

- Reexecutar a sonda ao vivo após a janela de quota free (sucesso de conteúdo
  ainda não observado em 2026-12-13: §1.3) e registrar o resultado aqui.
- Se a quota free apertar, reavaliar o transporte direto (Opção B) com chave
  Go/paga em `CORP_SWARM_MODEL`/base configuráveis -- sem trocar o protocolo
  de marcadores.
- Promover `IMP-0078` a `VERIFIED` no merge do PR (padrão das ondas anteriores).
- Transporte OpenRouter opt-in (`CORP_SWARM_PROVIDER=openrouter`, chave só em env/`.env` do workspace): registrado como `IMP-0079` no backlog; implementação deliberadamente em PR separado após o merge do PR #106 (decisão do usuário em 2026-12-13).

## 6. Referências

- `IMP-0016`/`ADR-016` (swarm), `IMP-0038`/`ADR-034` (executores plugáveis),
  `IMP-0061`/`ADR-056` (proveniência `AGENT_EXECUTED`/`STATIC_PROXY`),
  `IMP-0067`/`ADR-060` (swarm nos gates), `IMP-0052`/`ADR-044` (reachability),
  `IMP-0053` (superseded). Docs OpenCode V2: Providers, Console/Harnesses,
  Build/API (`/api/experimental/generate/text`).
