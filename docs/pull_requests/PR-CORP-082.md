# PR-CORP-082 -- feat(orchestrator): IMP-0079 -- Transporte OpenRouter Opt-in do Executor LLM do Swarm

> **Branch**: `feat/IMP-0079-swarm-llm-openrouter`
> **Base**: `main` (`4f5844c`, merge do [PR #106](https://github.com/jonatanciamarro/corporate-engineer/pull/106))
> **Ref**: `ADR-065` (follow-up do `ADR-064 §5`), `IMP-0079`
> **Status**: `IMPLEMENTED` (aguardando merge)
> **Data**: `2026-12-13`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0079` |
| Categoria | `ORCHESTRATION` / `CAPABILITY` |
| Título | Segundo transporte (OpenRouter, opt-in) para o executor LLM do swarm do `IMP-0078` |
| ADR | `ADR-065` |
| Branch | `feat/IMP-0079-swarm-llm-openrouter` |
| Risco | `LOW-MEDIUM` (aditivo e opt-in: sem `CORP_SWARM_PROVIDER=openrouter` o comportamento é o do `IMP-0078`; egress externo só com decisão explícita) |

Decisões de Gate 1 com o usuário em 2026-12-13: provedor **opt-in explícito**
(`CORP_SWARM_PROVIDER=openrouter`) e entrega em **PR separado após o merge do
PR #106** — esta branch nasce da `main` `4f5844c` já com o `IMP-0078` mergeado.
Motivação: o usuário possui chave do OpenRouter; seus modelos `:free` têm quota
própria (20 req/min, 50 req/dia por conta), independente da quota free do
servidor local do OpenCode — que estava esgotada nas sondas do `IMP-0078`.

## 2. Problema / Limitação Atual

1. O executor LLM do `IMP-0078` só tinha o transporte pelo servidor local,
   cuja quota free é compartilhada com a sessão do harness (429 nas sondas).
2. Forçar o OpenRouter como padrão trocaria o egress (local -> externo) sem
   decisão registrada e acoplaria o harness a um provedor com chave.
3. Uma chave de API não pode entrar em DTO, log, erro ou commit — o desenho
   precisa resolver a credencial em runtime, fora das settings.

## 3. Mudanças

1. **`src/corporate_engineer/models/orchestration.py`**: `SwarmLLMSettings`
   ganha `provider: str = "opencode"` (sem campo de chave).
2. **`src/corporate_engineer/orchestrator/swarm_llm.py`**:
   - `CORP_SWARM_PROVIDER` resolvido em `resolve_swarm_llm_settings`: somente
     `openrouter` (case-insensitive) ativa o perfil externo; qualquer outro
     valor/default mantém `opencode`;
   - default de modelo por provedor: perfil OpenRouter usa
     `openrouter/meta/muse-ember-1.1:free` quando `CORP_SWARM_MODEL` está
     ausente (catálogo `:free` público revalidado em 2026-12-13: 11 modelos);
   - `resolve_openrouter_api_key(environ, cwd)`: ambiente primeiro, depois
     `.env` do workspace (busca ascendente limitada a 6 níveis, parse simples
     `KEY=VALUE` com aspas opcionais) — nunca armazenada nas settings;
   - `default_openrouter_transport`: `urllib` stdlib para
     `POST https://openrouter.ai/api/v1/chat/completions`, headers
     `Authorization: Bearer`, `User-Agent: corporate-engineer-swarm/0.1`,
     `X-OpenRouter-Title: corporate-engineer`; timeout herdado das settings;
     HTTPError vira `openrouter:http-<code>`, demais falhas de rede viram
     `openrouter:transport-<tipo>` — nunca a chave ou o corpo da resposta;
   - o payload interno do executor passa a carregar `model_ref` (string):
     o transporte do servidor local traduz via `parse_model_ref` e o do
     OpenRouter extrai o slug após `openrouter/`;
   - `build_swarm_llm_executor_for` injeta o workspace do coordinator como
     `cwd` do transporte OpenRouter default (para achar o `.env`), e o
     `FallbackEvent` passa a carregar `primary=<provider>_generate_text`;
   - nas chamadas de produção (`environ=None`), `resolve_swarm_llm_settings`
     lê o `.env` do workspace como defaults sob o ambiente do processo
     (provider/modelo/enabled/timeout) — basta escrever as chaves no `.env`;
     mappings explícitos de `environ` (testes) nunca tocam o disco. Os testes
     existentes de gate/MCP ganharam pinos de `CORP_SWARM_PROVIDER=opencode`
     para ficarem herméticos mesmo com um `.env` local configurado.
3. **`.env.example`**: bloco do perfil OpenRouter opt-in (provider, modelo e
   `OPENROUTER_API_KEY` vazia — placeholders, nenhum segredo).
4. **Governança**: `ADR-065`, `IMP-0079` promovida a `IMPLEMENTED` no backlog,
   `state.md` (onda ativa + `IMP-0078` VERIFIED), este documento.
   Sem mudança de wire: nenhuma tool nova, nenhum domínio novo — os 6 elos já
   existentes do `IMP-0078` (DTO, exports, CLI/MCP via settings resolvidas por
   env, refiner, wiring, disparo vivo nos gates) continuam valendo.

## 4. TDD (RED → GREEN)

`tests/test_swarm_llm_openrouter_transport.py` (15 testes, RED confirmado por
`ImportError` antes da implementação + 1 falha de comportamento no
carregamento via `.env`; opener fake, **zero rede**), incluindo a resolução
de settings pelo `.env` do workspace quando `environ` não é passado:

- resolução de provedor: default `opencode`, explícito `openrouter`, valor
  desconhecido -> `opencode`, modelo default por provedor e override por
  `CORP_SWARM_MODEL`;
- DTO sem campo de chave e dump sem o segredo;
- resolução da chave: ambiente prevalece sobre `.env`; `.env` do workspace
  como fallback; ausência retorna vazio;
- transporte: URL, header `Authorization`, corpo `{model: slug, messages}`
  exatos; chave ausente não chama a rede; HTTP 429 vira erro tipado sem
  vazar a chave;
- executor: sem chave (provedor opt-in) degrada para
  `FALLBACK_DETERMINISTIC:OK` com `FallbackEvent` `openrouter:*`; resposta
  `choices` vira `LLM:APPROVED` com a justificativa.

`tests/test_swarm_llm_executor.py` (suíte do `IMP-0078`) segue verde com a
asserção de payload atualizada para `model_ref`.

## 5. Evidência de catálogo/limites (sem rede autenticada)

`GET https://openrouter.ai/api/v1/models` (público, 2026-12-13): 11 modelos
`:free`, incluindo `meta/muse-ember-1.1:free`, `nvidia/nemotron-3.5-lightning:free`
e `google/gemma-4-31b-it:free`. Limites `:free` documentados: 20 req/min e
50 req/dia por conta (<US$10 comprados) ou 1000/dia (≥US$10). Nenhuma chamada
autenticada foi feita: a chave do usuário não transita por esta sessão — o
smoke ao vivo fica para quando ele a colocar no `.env` local (follow-up do
`ADR-065 §5`).

## 6. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **621 passed** (606 do `IMP-0078` + 15 novos), 223 deselected, 162.73 s; 1 falha pré-existente (abaixo) |
| `ruff check .` / `ruff format --check .` | **0 erros** / 354 arquivos formatados |
| `mypy .` | **0 erros** (189 arquivos; o run completo pegou 1 erro de tipo no teste novo — `HTTPError hdrs` — corrigido e revalidado) |
| Secret scan | **PASS** (0 vazamentos, incl. arquivos novos) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** |

**Falha pré-existente isolada:** `test_golden_dry_run_pipeline_snapshot` —
a mesma não-hermeticidade ao artefato ONNX local (`models/model_int8.onnx`,
gitignored) provada por A/B no [PR-CORP-081](PR-CORP-081.md) §6: sem o artefato
passa (condição do CI), com ele o campo `test_files` vira `test_sysinit_*`.
Não é causada por esta mudança (nenhum módulo do caminho do golden foi
tocado) e o hook `pre-push` reprova/aprova exatamente por essa condição.

## 7. Risco, Blast Radius & Rollback

- **Blast radius**: `orchestrator/swarm_llm.py`, `models/orchestration.py`
  (campo `provider`), `.env.example`, testes e governança. Nenhum
  comportamento muda sem o opt-in.
- **Rollback**: remover `CORP_SWARM_PROVIDER` volta ao servidor local em
  runtime; reversão total via revert do PR (transporte aditivo).
- **Reachability/Wiring**: nenhum módulo novo — `swarm_llm.py` já é alcançável
  dos roots de hooks/MCP desde o `IMP-0078`.

## 8. Checklist

- [x] Gate 1 com decisões do usuário (opt-in explícito + PR separado pós-merge do #106)
- [x] TDD RED → GREEN (12 testes novos + suíte do executor verde, zero rede)
- [x] `ADR-065` + backlog `IMP-0079` + `.env.example`
- [x] Pre-Flight final (smoke serial 621 passed + 1 falha pré-existente provada; Ruff 0; Mypy 0 [189]; Secrets/Wiring/Structure/Contracts PASS)
- [ ] Smoke ao vivo com a chave do usuário no `.env` dele (`ADR-065 §5`)
- [x] `state.md` com contagens finais do pre-flight
