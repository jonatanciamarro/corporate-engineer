# PR-CORP-084 -- feat(orchestrator): IMP-0080 -- Provedor Genérico OpenAI-Compatible (Coarena) do Executor LLM do Swarm

> **Branch**: `feat/IMP-0080-generic-provider`
> **Base**: `main` (`f609f2b`, merge do [PR #108](https://github.com/jonatanciamarro/corporate-engineer/pull/108))
> **Ref**: `ADR-066`, `IMP-0080` (registrado APPROVED no PR #108)
> **Status**: `IMPLEMENTED` (aguardando merge)
> **Data**: `2026-12-13`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0080` |
| Categoria | `ORCHESTRATION` / `CAPABILITY` |
| Título | Perfil genérico OpenAI-compatible (Coarena) para o executor LLM do swarm, reusando o núcleo HTTP do `IMP-0079` |
| ADR | `ADR-066` |
| Branch | `feat/IMP-0080-generic-provider` |
| Risco | `LOW` (aditivo e opt-in: defaults inalterados; núcleo HTTP extraído com suíte pré-existente verde) |

O usuário pediu primeiro uma **auditoria completa ao vivo** do projeto e
autorizou seguir com o `IMP-0080` se tudo estivesse verde. A auditoria
(2026-12-13) confirmou: hooks 5/5, plugin `node --check`, MCP 24 tools
(stdio 24/24, `env_doctor` HEALTHY), `/sysinit`/`doctor` PASS, gates/staff/
swarm ao vivo com fases na ordem e contratos PASS, subagente `explore` +
roster de agentes com contratos ECC. Únicas ressalvas: `state.md`
desatualizado pós-merge (corrigido nesta branch) e o golden não-hermético ao
artefato ONNX local (pré-existente, provado por A/B). A **Fase 0 foi refeita
explicitamente** antes do fechamento: refiner (`orchestrator`, 0.9) →
contexto (branch/state sincronizados) → `o-que-voce-faria` (`D4/CONFIRM`) →
mentor, com `PhaseContractAuditor` PASS e 0 violações.

## 2. Problema / Limitação Atual

O `.env` do workspace já contém credenciais Coarena válidas desde 2026-12-03,
mas nenhum transporte as utilizava: o executor LLM só falava com o servidor
local do OpenCode (default) e com o OpenRouter (opt-in do `IMP-0079`). Faltava
um perfil de provedor OpenAI-compatible — a Coarena fala exatamente esse
protocolo (`POST /chat/completions`).

## 3. Mudanças

1. **`orchestrator/swarm_llm.py`**:
   - núcleo `_openai_compatible_transport(payload, settings, *, url, api_key,
     label, opener)` com o POST Chat Completions compartilhado (headers,
     timeout das settings, erros tipados `<label>:http-<code>` /
     `api-key-not-configured` / `base-url-not-configured` /
     `model-not-configured`, nunca a chave);
   - `default_openrouter_transport` vira wrapper fino (comportamento e razões
     de erro preservados — suíte de 15 testes intacta);
   - novos `default_coarena_transport` (base `CORP_SWARM_BASE_URL` >
     `COARENA_OPENAI_BASE_URL` > `https://coarena.ai/api/v1`; chave
     `COARENA_API_KEY` env>`.env`; modelo default
     `coarena/<COARENA_MODEL|deepseek-v4-1-flash-1017>`) e
     `default_openai_compatible_transport` (base `CORP_SWARM_BASE_URL`
     obrigatória; chave `CORP_SWARM_API_KEY` > `OPENROUTER_API_KEY`);
   - `_provider_slug` substitui `_openrouter_slug` (resto do `model_ref` após
     `<provider>/`); seleção de transporte por provedor no executor e no
     `build_swarm_llm_executor_for` (com `cwd` do workspace para o `.env`);
   - `CORP_SWARM_PROVIDER` aceita `coarena`/`openai-compatible` além de
     `openrouter`; desconhecido segue para `opencode`.
2. **`.env.example`**: bloco comentado do perfil Coarena/genérico.
3. **Governança**: `ADR-066`, `IMP-0080` → `IMPLEMENTED` no backlog,
   `state.md` (branch/onda ativa do `IMP-0080`, `IMP-0079` VERIFIED), este
   documento. Nenhum DTO novo (o campo `provider` é do `IMP-0079`); nenhuma
   tool/domínio novo.

## 4. TDD (RED → GREEN)

`tests/test_swarm_llm_coarena_transport.py` (13 testes, RED confirmado por
`ImportError` antes da implementação; opener fake, **zero rede**):

- resolução: modelo default a partir de `COARENA_MODEL`, fallback histórico,
  override por `CORP_SWARM_MODEL`, aceite de `openai-compatible`;
- transporte Coarena: URL default e override de base (com/sem barra final),
  header `Authorization`, corpo `{model: slug, messages}`, chave via `.env`
  do workspace;
- erros tipados sem vazar a chave: ausente, HTTP 401, base ausente (genérico);
- executor: sem chave degrada `FALLBACK_DETERMINISTIC:OK` com evento
  `coarena:*`; resposta `choices` vira `LLM:APPROVED`;
- Gate 1 consome `REJECTED` via Coarena (downgrade `REPROMPT`) com o
  transporte monkeypatchado — zero rede.

Suítes do executor (`test_swarm_llm_executor.py` +
`test_swarm_llm_openrouter_transport.py` + novo): **47 passed**.

## 5. Evidência ao vivo (Coarena)

Com a chave já presente no `.env` do workspace (2026-12-13): duas tentativas
via CLI `swarm` (1 papel) retornaram **`coarena:http-503`** com fallback
rotulado correto (`STATIC_PROXY`, proofs), e o catálogo público
`GET /api/v1/models` também retornou **503** — a API da Coarena estava
integralmente indisponível no momento (não é 401/chave nem slug de modelo).
O transporte está provado por testes fake + caminho de erro ao vivo; o
conteúdo fica para quando o provedor voltar (`ADR-066 §5`). Nenhuma quota de
outro provedor foi consumida por estas sondas além das 6 chamadas dos gates
OpenRouter da auditoria.

## 6. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **638 passed** (625 do `IMP-0081` + 13 novos), 223 deselected, 138.69 s; 1 falha pré-existente (golden não-hermético ao artefato ONNX local, provada por A/B desde o PR #106 — CI sem artefato passa) |
| `ruff check .` / `ruff format --check .` | **0 erros** / 359 arquivos formatados |
| `mypy .` | **0 erros** (191 arquivos) |
| Secret scan (com a chave OpenRouter real no `.env` local) | **PASS** (exclusão de `.env` locais do `IMP-0081` funcionando) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** |
| Auditoria ao vivo prévia (hooks/MCP/plugin/gates/staff/swarm/subagentes/fases) | verde, com Fase 0 refeita na ordem e contratos PASS (ver §1) |

## 7. Risco, Blast Radius & Rollback

- **Blast radius**: `orchestrator/swarm_llm.py`, `.env.example`, testes e
  governança. Defaults e protocolo do executor inalterados.
- **Rollback**: remover o opt-in volta aos transportes anteriores; revert do
  PR restaura o `IMP-0079` (wrappers mantêm assinaturas públicas).

## 8. Checklist

- [x] Auditoria completa ao vivo verde antes de implementar (hooks/MCP/plugin/gates/staff/swarm/subagentes/fases)
- [x] Fase 0 refeita na ordem (refiner → contexto → o-que-voce-faria → mentor), contratos PASS
- [x] TDD RED → GREEN (13 testes novos, zero rede; 47 no conjunto do executor)
- [x] `ADR-066` + backlog + `.env.example` + `state.md`
- [x] Pre-Flight final (smoke serial 638 passed + 1 falha pré-existente; Ruff 0; Mypy 0 [191]; Secrets/Wiring/Structure/Contracts PASS)
- [ ] Smoke de conteúdo Coarena quando o provedor voltar (`ADR-066 §5`)
