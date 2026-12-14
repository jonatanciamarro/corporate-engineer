# PR-CORP-083 -- docs(backlog)+fix(quality): Registro do IMP-0080 (APPROVED) + Exclusão de .env Locais do Secret Scan (IMP-0081)

> **Branch**: `docs/IMP-0080-generic-provider-registry`
> **Base**: `main` (`b8da755`, merge do [PR #107](https://github.com/jonatanciamarro/corporate-engineer/pull/107))
> **Ref**: `IMP-0080` (registro), `IMP-0081` (fix)
> **Status**: `IMPLEMENTED` (aguardando merge)
> **Data**: `2026-12-13`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0080` (registro) + `IMP-0081` (fix) |
| Categoria | `GOVERNANCE` + `SECURITY`/`QUALITY` |
| Título | Registrar o provedor genérico Coarena como APPROVED (queued) e corrigir o secret scan para não varrer o `.env` local |
| Branch | `docs/IMP-0080-generic-provider-registry` |
| Risco | `LOW` (exclusão apenas de arquivos `.env` locais git-ignored; templates seguem escaneáveis) |

## 2. Problema / Limitação Atual

1. O usuário pediu apenas o **registro aprovado** do provedor genérico
   OpenAI-compatible (Coarena) para depois — a chave Coarena já está no `.env`
   local, mas nenhum transporte a utiliza ainda.
2. Ao configurar o `.env` para o OpenRouter (`IMP-0079`, mergeado no PR #107),
   o `CanonicalSecretScanner.scan_directory` passou a reprovar **todo**
   pre-flight/hook local: ele ignorava diretórios ocultos, mas varria arquivos
   dotfile como `.env`, e a chave `sk-or-…` casa o padrão `OpenAI API Key`.
   O `.env` é git-ignored e é o lugar sancionado das credenciais locais —
   varrê-lo pune a configuração correta. O mesmo falso positivo derrubava o
   parecer determinístico do papel `security-reviewer` no swarm ao vivo.

## 3. Mudanças

1. **Backlog**: seção `IMP-0080` registrada como `APPROVED` (queued —
   implementação sob demanda em PR próprio; nenhum código do provedor Coarena
   nesta entrega) e seção `IMP-0081` com o desenho do fix do scanner.
2. **`src/corporate_engineer/quality/secret_scanner.py`**:
   `scan_directory` pula arquivos `.env`/`.env.*` locais, exceto os templates
   commitáveis (`.env.example`, `.env.sample`, `.env.template`), que seguem
   escaneáveis. `scan_file` explícito não muda.
3. **`state.md`**: branch ativa e onda atualizados para esta branch de
   registro+fix; `IMP-0079` consta como entregue (PR #107).

## 4. TDD (RED → GREEN)

`tests/test_secret_scanner_dotenv_exclusion.py` (4 testes, RED confirmado
antes do fix — `.env` varrido com 3 findings):

- `scan_directory` ignora `.env`, `.env.local` e `.env.production` aninhado;
- `.env.example` com segredo real continua detectado (1 finding);
- arquivo comum (`app.py`) com segredo continua detectado;
- `scan_file` explícito sobre `.env` continua detectando.

Resultado: **25 passed** no arquivo novo + `test_imp0031_security_and_storage.py`;
script standalone `secret_scanner.py .` **PASS** com a chave OpenRouter real
presente no `.env` local.

## 5. Evidência ao vivo (pós-fix)

`corporate-engineer swarm --mode consensus --roles security-reviewer` com a
chave OpenRouter no `.env` (2026-12-13):

- Antes do fix: evidência determinística `1 secret(s) detected` (`.env`) e
  veto determinístico sobre o `APPROVED` da LLM → consenso `REJECTED`
  (`1 AGENT_EXECUTED`), com a LLM justificando que o segredo era só o `.env`;
- Depois do fix: **`LLM:APPROVED [security-reviewer
  model=openrouter/meta/muse-ember-1.1:free]`** — "CanonicalSecretScanner
  detected 0 secrets in the workspace scope, supporting that the key is kept
  in env rather than exposed" — consenso `APPROVED`, `1 AGENT_EXECUTED`.

É a primeira evidência de **conteúdo** LLM ao vivo do executor (nos transportes
OpenCode/OpenRouter), via chave do próprio usuário no `.env` dele.

## 6. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **625 passed** (621 do `IMP-0079` + 4 novos do scanner), 223 deselected, 267.74 s; 1 falha pré-existente (golden não-hermético ao artefato ONNX local, provada por A/B no PR #106 — CI sem artefato passa) |
| `ruff check .` / `ruff format --check .` | **0 erros** / 356 arquivos formatados |
| `mypy .` | **0 erros** (190 arquivos) |
| Secret scan (standalone + audits) | **PASS com a chave OpenRouter real presente no `.env` local** (exclusão de `.env` locais funcionando) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** |

## 7. Risco, Blast Radius & Rollback

- **Blast radius**: `quality/secret_scanner.py` (exclusão no scan de diretório),
  backlog, `state.md`, este documento e o teste novo. Nenhum padrão de detecção
  alterado; templates `.env.*` versionáveis continuam escaneados.
- **Rollback**: revert do commit do scanner restaura a varredura anterior
  (e os falsos positivos locais junto); o registro `IMP-0080` é documental.

## 8. Checklist

- [x] Registro `IMP-0080` como `APPROVED` no backlog (sem código do provedor)
- [x] TDD RED → GREEN do fix do scanner (4 testes) + suíte vizinha verde
- [x] Evidência ao vivo OpenRouter (conteúdo) via CLI `swarm`
- [x] Pre-Flight final (smoke serial 625 passed + 1 falha pré-existente; Ruff 0; Mypy 0 [190]; Secrets/Wiring/Structure/Contracts PASS)
- [x] `state.md` sincronizado com a branch (contrato `state-branch`)
