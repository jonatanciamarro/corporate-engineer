# ADR-066: Provedor Genérico OpenAI-Compatible (Coarena) para o Executor LLM do Swarm (`IMP-0080`)

- **Status**: Aceito (2026-12-13) -- implementação na branch `feat/IMP-0080-generic-provider`
- **Data**: 2026-12-13
- **Ticket / Melhoria**: `IMP-0080` (registrado APPROVED no PR #108; implementação sob demanda autorizada pelo usuário após auditoria completa do projeto)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Evidência

O `IMP-0053` original (2026-12-03) configurou a API Coarena no `.env` do
workspace (`COARENA_API_KEY`, `COARENA_OPENAI_BASE_URL=https://coarena.ai/api/v1`,
`COARENA_ANTHROPIC_BASE_URL`, `COARENA_MODEL=deepseek-v4-1-flash-1017`) e foi
validado nos dois protocolos à época. Quando o executor LLM do swarm nasceu
(`IMP-0078`, transporte local do OpenCode) e ganhou o perfil OpenRouter
(`IMP-0079`), a credencial Coarena ficou sem transporte: o que faltava era
código, não credencial. O `IMP-0079` foi registrado como `APPROVED`/queued nos
termos do `ADR-064 §2` (Opção C rejeitada para o *primeiro* transporte — o
pedido era o harness) e implementado agora como perfil adicional.

Verificações ao vivo em 2026-12-13 (com a chave já presente no `.env`):

- `GET https://coarena.ai/api/v1/models` -> **HTTP 503**;
- `POST /chat/completions` via CLI `swarm` (2 tentativas) -> **HTTP 503**
  (`coarena:http-503`), degradação para o determinístico rotulado correta.

Ou seja: a API da Coarena estava indisponível no momento (catálogo público
também 503 — não é 401/chave nem slug específico de modelo). O transporte está
provado por testes com opener fake e pelo caminho de erro ao vivo; o sucesso de
*conteúdo* fica como follow-up quando a Coarena voltar — mesmo padrão de
evidência honesta dos ADRs anteriores.

## 2. Opções Consideradas

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: perfil `coarena` + genérico `openai-compatible` reusando um núcleo HTTP único | Uma implementação só para N endpoints compatíveis; Coarena ganha perfil nomeado com defaults do `.env` existente; OpenRouter vira wrapper fino | Refatora o transporte do `IMP-0079` (mitigado pela suíte existente de 15 testes) | **Aceita** |
| B: perfil `coarena` hardcoded sem variante genérica | Superfície menor | Cada endpoint futuro vira um PR; base URL/chave hardcoded por provedor | Rejeitada |
| C: trocar o default para Coarena | Usaria a chave já presente | Quebra a decisão do `ADR-064` (harness primeiro) e do `ADR-065` (opt-in explícito); egress sem registro | Rejeitada |

## 3. Decisão

1. **Provedores**: `CORP_SWARM_PROVIDER` aceita `coarena` e `openai-compatible`
   além de `openrouter`; desconhecido segue caindo para `opencode` (local).
2. **Núcleo único**: `_openai_compatible_transport` (POST `{base}/chat/completions`,
   `urllib` stdlib, headers Bearer/UA/título) recebe URL e chave já resolvidas;
   `default_openrouter_transport`, `default_coarena_transport` e
   `default_openai_compatible_transport` são wrappers finos de configuração.
3. **Resolução por perfil** (ambiente > `.env`, via settings já mescladas no
   `IMP-0079`): coarena — base `CORP_SWARM_BASE_URL` > `COARENA_OPENAI_BASE_URL`
   > `https://coarena.ai/api/v1`, chave `COARENA_API_KEY`, modelo default
   `coarena/<COARENA_MODEL>` (fallback `deepseek-v4-1-flash-1017`); genérico —
   base `CORP_SWARM_BASE_URL` (obrigatória; sem ela, erro tipado
   `openai-compatible:base-url-not-configured`), chave `CORP_SWARM_API_KEY` >
   `OPENROUTER_API_KEY`, modelo somente via `CORP_SWARM_MODEL`.
4. **Slug**: o resto do `model_ref` após o prefixo `<provider>/` (genérico via
   `_provider_slug`); sem prefixo, o `model_ref` inteiro é o slug.
5. **Protocolo intacto**: veredito/veto/marcadores/fallback do `ADR-064` valem
   para todos os perfis; erros viram `<label>:http-<code>` / `api-key-not-configured`
   / `base-url-not-configured` / `model-not-configured`, sempre sem a chave.

## 4. Consequências, Blast Radius & Rollback

- **Positivas**: credencial Coarena já presente no `.env` passa a servir aos
  gates sob opt-in; qualquer endpoint OpenAI-compatible futuro é configuração,
  não código; OpenRouter preserva comportamento (suíte de 15 testes intacta).
- **Negativas / Riscos**: a Coarena estava em 503 integral na implementação
  (conteúdo pendente de disponibilidade do provedor); egress externo continua
  restrito ao opt-in explícito; limites de quota da Coarena não foram
  revalidados (API fora do ar) -- revalidar no smoke ao vivo futuro.
- **Blast Radius**: `orchestrator/swarm_llm.py` (núcleo HTTP + wrappers +
  resolução), `.env.example`, testes; nenhum outro módulo (o campo `provider`
  do DTO já existia desde o `IMP-0079`).
- **Rollback**: remover o opt-in volta ao comportamento anterior; revert do PR
  restaura o transporte anterior (os wrappers públicos mantêm assinaturas).

## 5. Follow-ups

- Smoke de conteúdo ao vivo quando a API da Coarena voltar (usar somente a
  chave já presente no `.env`); registrar veredito (nunca a chave) no turnover.
- Se a Coarena oscilar, reavaliar timeout/retry com backoff no transporte HTTP
  (hoje: uma tentativa por papel, fallback imediato).

## 6. Referências

- `IMP-0078`/`ADR-064` (executor + transporte local), `IMP-0079`/`ADR-065`
  (perfil OpenRouter), `IMP-0080` (backlog), validação original da Coarena em
  2026-12-03 (`state.md` histórico), docs OpenRouter (formato Chat Completions).
