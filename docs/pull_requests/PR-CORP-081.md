# PR-CORP-081 -- feat(orchestrator,mcp,cli): IMP-0078 -- Executor LLM do Swarm via Servidor Local do OpenCode

> **Branch**: `feat/IMP-0078-swarm-llm-opencode-gates`
> **Base**: `main` (`89cb15a`, pós-merge `PR #105`)
> **Ref**: `ADR-064`, `IMP-0078` (supersede `IMP-0053`)
> **Status**: `IMPLEMENTED` (aguardando merge)
> **Data**: `2026-12-13`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0078` |
| Categoria | `ORCHESTRATION` / `CAPABILITY` |
| Título | Ligar uma LLM ao swarm do projeto a partir do harness (Gates 1/2 automáticos) |
| ADR | `ADR-064` |
| Branch | `feat/IMP-0078-swarm-llm-opencode-gates` |
| Risco | `MEDIUM` (novo egress para o servidor local; fallback determinístico rotulado; nenhum comportamento legado sem marcador é alterado) |

Decisões de Gate 1 tomadas com o usuário em 2026-12-13: ativação **automática
nos Gates 1/2**, **fallback determinístico rotulado**, veredito
**`APPROVED`/`REJECTED` estruturado** e modelo default da família DeepSeek
V4.1 Flash. O usuário usa o **plano free** do OpenCode e perguntou se "apenas
a chave" bastaria -- a resposta técnica está no `ADR-064 §1/§2`: para modelos
free, só o servidor local do harness responde; chave direta na Inference API
retorna 403. Nenhuma chave foi pedida, lida ou armazenada.

## 2. Problema / Limitação Atual

1. O `SwarmCoordinator` já era plugável (`RoleExecutor`) e já disparava nos
   Gates 1/2 (`graph._run_swarm_review`), via MCP `swarm_consensus` e via CLI
   `swarm` -- mas sempre com analisadores determinísticos (`STATIC_PROXY`).
   Faltava exatamente a LLM produzindo os pareceres.
2. Não existia cliente LLM em `src/` (o `IMP-0053`, cliente Coarena tipado,
   aguardava aprovação desde 2026-12-03).
3. Um executor LLM ingênuo quebraria três invariantes do projeto: honestidade
   de proveniência (`AGENT_EXECUTED` falso em fallback), veto de evidência
   dura (LLM aprovando sobre segredo detectado) e egress de segredos no prompt.

## 3. Mudanças

1. **Novo `src/corporate_engineer/orchestrator/swarm_llm.py`** (394 LOC):
   - `resolve_swarm_llm_settings`: auto = sessão do harness
     (`OPENCODE_SESSION_ID`) e nunca sob pytest (`PYTEST_CURRENT_TEST`);
     `CORP_SWARM_LLM=1/off` força/mata; `CORP_SWARM_MODEL` (default
     `opencode/deepseek-v4.1-flash-free#low`); `CORP_SWARM_LLM_TIMEOUT_S`
     (default 30 s, clamp 5..120); `CORP_OPENCODE_BIN` ou descoberta do CLI
     empacotado do desktop (`which` -> caminho conhecido do Windows).
   - `default_opencode_transport`: `subprocess.run([cli, "api", "post",
     "/api/experimental/generate/text", "--data", json], shell=False)`;
     erros do servidor (`_tag`/`reason`/`status`, p.ex. 429 de quota) viram
     `SwarmLLMTransportError` sem vazar prompt/stderr.
   - `build_swarm_llm_executor`: roda o analisador determinístico primeiro
     (evidência), monta prompt limitado e redigido pelo
     `CanonicalSecretScanner` (contrato <=1200, target/evidência/tools <=800
     chars), chama o transporte injetável e interpreta o veredito:
     `LLM:APPROVED` só com evidência OK; `APPROVED` sobre falha dura vira
     `LLM:REJECTED` com veto declarado; qualquer falha/unparseable cai para
     `FALLBACK_DETERMINISTIC:OK|FAIL` + `FallbackEvent`.
   - `gate_executor_for` / `run_gate_swarm_review`: seleção do executor do
     gate e o corpo extraído de `AutonomousEngineeringGraph._run_swarm_review`
     (extração ADR-061: `graph.py` 1015 -> 981 LOC no baseline estrutural).
2. **`orchestrator/swarm.py`**: `dispatch_task` interpreta os marcadores
   (`LLM:REJECTED` falha a tarefa com justificativa no `error`;
   `FALLBACK_DETERMINISTIC:*` rotula `STATIC_PROXY`). Executores legados sem
   marcador mantêm a semântica `AGENT_EXECUTED` intacta.
3. **`orchestrator/graph.py`**: `_run_swarm_review` vira wrapper fino para
   `run_gate_swarm_review` (Gates 1/2 automáticos com LLM dentro do harness;
   determinístico fora dele/pytest/kill-switch).
4. **MCP**: spec `swarm_consensus` ganha `use_llm` (true força, false
   desliga, ausente = auto-detecção) e o payload devolve
   `swarm_llm {requested, active, model_ref}`; sem LLM o comportamento
   determinístico anterior é preservado (`role_executor` continua `None`).
5. **CLI**: `swarm --llm/--no-llm` (default: auto-detecção); o formato
   markdown declara `LLM Swarm: active=... model=...`.
6. **DTOs**: `SwarmLLMSettings` e `SwarmLLMVerdict` em
   `models/orchestration.py` (sem credencial -- o servidor é dono da conta),
   re-exportados em `models/__init__.py`; golden de superfície regenerado
   (+2 nomes).
7. **Refiner**: domínio `orchestrator` reconhece `swarm llm`, `swarm-llm`,
   `generate/text`, `opencode api` e aponta `orchestrator/swarm_llm.py`.
8. **Governança**: `ADR-064`, `IMP-0078` no backlog (`IMP-0053` superseded),
   baseline estrutural podado (`graph.py` 1015 -> 981), este documento e
   turnover em `state.md`.

## 4. TDD (RED → GREEN)

`tests/test_swarm_llm_executor.py` (19 testes, RED confirmado por
`ImportError` antes da implementação):

- parsing de `Model.Ref` (`provider/model#variant` e bare) e do veredito na
  primeira linha;
- resolução de settings: auto on/off por sessão do harness, off sob pytest,
  force/kill-switch, overrides de modelo/timeout/CLI com clamp;
- executor: `APPROVED` -> `AGENT_EXECUTED`; `REJECTED` -> tarefa falha e
  consenso `REJECTED`; erro de transporte (429 simulado) e resposta
  unparseable -> fallback `STATIC_PROXY` com `FallbackEvent`;
- veto: evidência determinística falha derruba `APPROVED` da LLM;
- egress: segredo sintético montado por concatenação **não** aparece no
  prompt enviado e o prompt é limitado;
- Gate 1 consome `REJECTED` da LLM (downgrade para `REPROMPT`);
- MCP `swarm_consensus` com `use_llm=true/false` reporta `swarm_llm.active`
  correto e o `execution_kind` honesto.

Transporte falso injetável em todos os testes de executor/gate/MCP: **zero
rede na suíte**.

## 5. Sondas ao vivo (antes da implementação)

Contra o servidor local v2.5.1 (`opencode api`, descoberta automática):

| Sonda | Resultado |
|---|---|
| `GET /api/info` | serviço em `127.0.0.1:28894`, capabilities ok |
| `POST /api/experimental/generate/text` (default `muse-ember-1.1-free`) | 429 `rate_limit` (quota free esgotada, retry ~65 min) -- transporte provado até o provedor |
| idem com `subq-savant-1.4-free` | 429 idem (quota compartilhada) |
| idem com `deepseek-v4.1-flash-free` sem variant | 404 `ModelNotFoundError` (apesar de listado enabled em `/api/model`) |
| idem com `variant: "low"` | 429 (resolve; só a quota bloqueia) |

Conclusão registrada no `ADR-064`: sucesso de **conteúdo** fica para a
janela de quota free (follow-up §5); até lá, 429 degrada para determinístico
rotulado -- comportamento já coberto pelos testes com transporte falso.

Rodada ao vivo pós-implementação via CLI (`swarm --llm`, 2026-12-14T01:14Z):
a primeira tentativa caiu em `ModelNotFoundError` transitório do registro de
modelos do servidor; o retry resolveu o modelo e degradou por
`rate_limit:429`, com `FallbackEvent` em stderr, `execution_kind=STATIC_PROXY`
e consenso declarando a proveniência (`0 AGENT_EXECUTED, 1 STATIC_PROXY`) --
exatamente o comportamento honesto projetado.

## 6. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **606 passed**, 223 deselected, 118.81 s; 1 falha pré-existente (abaixo) |
| `ruff check .` / `ruff format --check .` | **0 erros** / 351 arquivos formatados |
| `mypy .` | **0 erros** (188 arquivos) |
| Secret scan (`CanonicalSecretScanner` + script standalone) | **PASS** (0 vazamentos) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** |
| Suítes vizinhas (swarm/gate/MCP/CLI/refiner/estrutural) | verdes, incluindo `test_swarm_llm_executor.py` (19) |

**Falha pré-existente isolada (não causada por este PR):**
`test_golden_dry_run_pipeline_snapshot` falha neste workspace apenas no campo
`test_files` (`test_sysinit_happy_path` vs golden `test_skills_happy_path`).
Prova A/B executada: renomeando temporariamente `models/model_int8.onnx`
(artefato gitignored, ausente em CI) o teste **passa**; restaurado o artefato,
volta a falhar. O prompt do golden não casa nenhum keyword do refiner (cai na
detecção semântica ONNX/heurística) -- a mesma não-hermeticidade ao artefato
local já registrada no [PR-CORP-080](PR-CORP-080.md) §5.5. Os keywords
adicionados por este PR ficam no fim da lista do domínio `orchestrator` e não
alteram os textos de escolha (`keywords[:5]`) da detecção semântica. Em CI
(sem o artefato) o teste passa com o golden commitado; por isso o golden **não**
foi regenerado para `sysinit`.

## 7. Risco, Blast Radius & Rollback

- **Blast radius**: `orchestrator/swarm_llm.py` (novo), `swarm.py`, `graph.py`,
  `mcp/tool_handlers.py`, `mcp/tool_specs.py`, `cli/commands/orchestrator.py`,
  `models/orchestration.py`, `models/__init__.py`, `prompt/refiner.py`,
  golden de superfície, baseline estrutural, testes e governança.
- **Rollback**: `CORP_SWARM_LLM=off` em runtime; reversão total via revert do
  PR (caminho determinístico intacto).
- **Reachability/Wiring**: módulo novo alcançável dos dois roots
  (hooks via `graph` -> `swarm_llm` e MCP via `tool_handlers`) -- auditado
  por `audit --wiring` no gate final.

## 8. Checklist

- [x] Gate 1 com decisões do usuário registradas (ativação/fallback/veredito/modelo/plano free)
- [x] TDD RED → GREEN (19 testes, zero rede)
- [x] `ADR-064` + backlog `IMP-0078` (supersede `IMP-0053`)
- [x] Baseline estrutural podado sem crescimento (`graph.py` 1015 -> 981)
- [x] Pre-Flight final (smoke serial 606 passed + 1 falha pré-existente provada por A/B; Ruff 0; Mypy 0; Secrets/Wiring/Structure/Contracts PASS)
- [ ] Reteste ao vivo após janela de quota free (`ADR-064 §5`) -- degradação ao vivo já observada (429 rotulado)
- [x] `state.md` turnover da onda
