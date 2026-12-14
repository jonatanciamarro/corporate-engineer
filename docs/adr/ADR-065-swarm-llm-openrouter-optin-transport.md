# ADR-065: Transporte OpenRouter Opt-in para o Executor LLM do Swarm (`IMP-0079`)

- **Status**: Aceito (2026-12-13) -- implementação na branch `feat/IMP-0079-swarm-llm-openrouter`, PR separado após o merge do PR #106 (decisão do usuário)
- **Data**: 2026-12-13
- **Ticket / Melhoria**: `IMP-0079` (follow-up do `ADR-064 §5`)
- **Autores**: Corp-Pipeline Master Orchestrator (decisões de Gate 1 registradas com o usuário)

---

## 1. Contexto & Evidência

O executor LLM do swarm (`IMP-0078`/`ADR-064`, mergeado no PR #106) tem um único
transporte: o servidor local do OpenCode (`POST /api/experimental/generate/text`
via CLI empacotada). Nas sondas de 2026-12-13 a quota free desse canal estava
esgotada (429 compartilhado com a sessão do harness), e o usuário possui chave
de API do OpenRouter, cujo catálogo `:free` tem quota própria e independente.

Verificações na documentação/catálogo públicos do OpenRouter (2026-12-13):

- `POST https://openrouter.ai/api/v1/chat/completions` é OpenAI-compatível:
  request `{model, messages:[{role, content}]}`, response
  `choices[0].message.content` -- formato que o `_extract_text` do executor já
  entende; headers `Authorization: Bearer <key>` e opcionais de atribuição
  (`HTTP-Referer`, `X-OpenRouter-Title`);
- limites dos modelos `:free`: **20 requests/min e 50 requests/dia no total da
  conta** (1000/dia se ≥US$10 em créditos já foram comprados);
- catálogo público `GET /api/v1/models` lista 11 modelos `:free` no momento,
  incluindo `meta/muse-ember-1.1:free` (contexto 1M) e a família
  `nvidia/nemotron-3.5-*:free` -- o catálogo rotaciona, logo o slug default é
  revalidável por configuração, nunca assumido como permanente.

## 2. Opções Consideradas

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: provedor opt-in `CORP_SWARM_PROVIDER=openrouter`, default continua o servidor local | Egress externo somente com decisão explícita do usuário; sem opt-in, comportamento byte-idêntico ao `IMP-0078`; chave fora de DTO/logs | Exige configurar a env (ou `.env`) uma vez | **Aceita** |
| B: auto-detecção pela presença da chave no ambiente | Zero configuração extra para quem já tem a chave exportada | Troca silenciosa de provedor/egress por efeito colateral de env alheia ao swarm | Rejeitada |
| C: cadeia de fallback (local -> OpenRouter -> determinístico) | Mais resiliente a 429 dos dois lados | Duas quotas e dois egressos por gate; complexidade de proveniência (qual transporte respondeu?) sem ganho proporcional | Rejeitada por ora (reavaliar se 429 virar regra) |
| D: SDK oficial do OpenRouter | Tipagem pronta | Dependência nova pesada para um POST; stdlib `urllib` já resolve com transporte injetável em teste | Rejeitada |

## 3. Decisão

1. **Provedor**: novo campo `SwarmLLMSettings.provider` (`"opencode"` default),
   resolvido de `CORP_SWARM_PROVIDER`; qualquer valor que não seja exatamente
   `openrouter` (case-insensitive) cai para `opencode` -- fail-safe local,
   nunca egresso silencioso. Nas chamadas de produção (sem `environ` explícito),
   as settings leem o `.env` do workspace como defaults sob o ambiente do
   processo -- pôr provider/modelo/chave no `.env` basta; mappings explícitos
   (testes) nunca leem arquivos.
2. **Chave**: `OPENROUTER_API_KEY` resolvida em runtime pelo transporte:
   ambiente primeiro, depois o `.env` do workspace (busca ascendente limitada,
   parse simples `KEY=VALUE`, valores com aspas aceitos). A chave **não** entra
   no DTO de settings, em logs nem em mensagens de erro; sem chave, o transporte
   falha tipado (`openrouter:api-key-not-configured`) e o executor cai no
   fallback determinístico rotulado já existente.
3. **Transporte**: `urllib` stdlib (`shell=False`, sem dependência nova), timeout
   herdado das settings (clamp 5..120 s), `User-Agent: corporate-engineer-swarm/0.1`.
   `model` é o slug do `model_ref` sem o prefixo `openrouter/`; default do perfil:
   `meta/muse-ember-1.1:free` (revalidar no catálogo ao trocar). Erros HTTP viram
   `openrouter:http-<code>` (só o código, nunca corpo/chave).
4. **Protocolo intacto**: veredito estruturado, veto determinístico, marcadores
   `LLM:*`/`FALLBACK_DETERMINISTIC:*`, redaction/limites do prompt e ativação
   (sessão do harness / force / kill-switch) são exatamente os do `ADR-064`; o
   payload interno passa a carregar `model_ref` (string) e cada transporte o
   traduz para o seu formato.
5. **Custo de quota**: cada gate consome até 3 chamadas (Gate 1 + Gate 2 = 6 por
   run de pipeline) -- no free sem créditos, ~8 runs/dia; documentado para o
   usuário não confundir "sem chave no servidor local" com "ilimitado".

## 4. Consequências, Blast Radius & Rollback

- **Positivas**: segunda quota free independente para os pareceres dos gates;
  provedor trocável por env, sem código; comportamento default inalterado.
- **Negativas / Riscos**: egress para provedor externo somente no opt-in
  (prompt redigido/limitado como no transporte local); churn do catálogo `:free`
  (slug aposentado -> `http-404` -> fallback rotulado, nunca crash); chave válida
  no ambiente de terceiros (CI) sem o opt-in **não** muda nada.
- **Blast Radius**: `orchestrator/swarm_llm.py`, `models/orchestration.py`
  (campo `provider`), `.env.example`, testes do executor; nenhum outro módulo.
- **Rollback**: remover `CORP_SWARM_PROVIDER` (volta ao servidor local) ou
  `git revert` do PR (transporte aditivo).

## 5. Follow-ups

- Smoke ao vivo somente com a chave do usuário no `.env` dele (nunca via chat);
  registrar o conteúdo do veredito (não a chave) no turnover.
- Se a quota free do OpenRouter apertar, reavaliar a Opção C (cadeia) ou o
  transporte direto da Inference API com chave Go/paga do `ADR-064 §5`.

## 6. Referências

- `IMP-0078`/`ADR-064` (executor e transporte local), `IMP-0079` (backlog),
  docs OpenRouter: Quickstart, Limits (modelos `:free`), catálogo público
  `GET /api/v1/models` consultado em 2026-12-13.
