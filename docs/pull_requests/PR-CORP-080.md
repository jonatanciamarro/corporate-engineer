# PR-CORP-080 -- chore(system_one,governance): IMP-0077 -- Limpeza dos Artefatos ONNX Residuais + Encerramento do IMP-0025

> **Branch**: `chore/IMP-0077-onnx-artifact-cleanup`
> **Base**: `main` (`3b05d59`, pós-merge `PR #103`)
> **Ref**: `ADR-062 §6`/`§9`, `IMP-0077`, `IMP-0025` / `ADR-023`
> **Merge**: [PR #104](https://github.com/jonatanciamarro/corporate-engineer/pull/104) / `c01bd4b` (2026-12-12)
> **Status**: `MERGED`
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED` (audit --strict **811 passed** | smoke **588 passed** | Ruff 0 [347 files] | Mypy 0 [186] | Secrets 0 | audit --wiring --strict PASS)

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0077` (limpeza) + `IMP-0025` (encerramento) |
| Categoria | `MAINTAINABILITY` / `EVIDENCE` / `GOVERNANCE` |
| Título | Limpeza dos artefatos ONNX residuais do Sistema 1 e encerramento do guarda-chuva de hooks E2E |
| ADR | `ADR-062 §6`/`§9`; `ADR-023` |
| Branch | `chore/IMP-0077-onnx-artifact-cleanup` |
| Risco | `LOW` (remove apenas caminhos já rejeitados pelo guard; nenhum peso ou threshold alterado) |

## 2. Problema / Limitação Atual

A revisão read-only do artefato ONNX ([PR-CORP-079](PR-CORP-079.md)) mostrou que:

1. `models/model.onnx` (632 MB) é um Qwen2 **CausalLM**, não um head NLI: o guard
   `_detect_causallm_config_mismatch` o rejeita em `41/41` casos. Mesmo assim ele era o
   **segundo** candidato de `_DEFAULT_MODEL_CANDIDATES`; se o Int8 faltasse, todo run cairia
   no fallback heurístico.
2. `models/generation_config.json` era um resíduo Qwen2 (`temperature`, `top_p`,
   `bos_token_id=151643`) ao lado do NLI DeBERTa — enganoso para quem inspeciona `models/`.
3. `system_one_nli_onnx_v2.zip` duplicava o Int8 com `config.json` divergente (não confiável
   como backup). No workspace atual o zip já não existia; a busca em `E:\projcts` confirmou a
   ausência.
4. O `IMP-0025` (hooks E2E) permanecia `IN_PROGRESS` mesmo com todas as suas entregas já
   mergeadas e vivas no loop.

## 3. Mudanças

1. **`src/corporate_engineer/system_one/nli_runtime.py`**: `_DEFAULT_MODEL_CANDIDATES` agora
   contém apenas `models/model_int8.onnx`; os caminhos CausalLM (`models/model.onnx` e
   `models/qwen_int8_onnx/model.onnx`) nunca são auto-descobertos. O guard
   `_detect_causallm_config_mismatch` permanece para caminhos explícitos.
2. **Mensagens de remediação**: `_infer_onnx_action_required` e o aviso de skip do
   `eval-holdout` apontam somente para `models/model_int8.onnx`.
3. **Artefatos**: `models/model.onnx` (632.089.277 bytes, git-ignored) e
   `models/generation_config.json` (256 bytes, rastreado) removidos. Restam
   `.gitkeep`, `config.json`, `model_int8.onnx` (172.323.297 bytes) e `tokenizer.json`
   (8.649.129 bytes).
4. **Governança**: `IMP-0077` e `IMP-0025` promovidos a `VERIFIED` no backlog; `state.md`
   atualizado (onda, checklist, registros, changelog); `ADR-062 §9` registra a revalidação.
5. **Golden de caracterização**: `tests/golden/run_pipeline_dry_run.json` regenerado
   (`test_skills_happy_path`) após comprovar que o valor `sysinit` era irreproduzível desde
   `4861dd0` com e sem o Int8; o teste ficou hermético ao artefato local.

## 4. TDD (RED → GREEN)

`tests/test_imp0077_onnx_artifact_cleanup.py` (3 testes, RED confirmado antes da implementação):

- candidatos default contêm somente `models/model_int8.onnx`;
- um `models/model.onnx` órfão **não** é auto-descoberto (retorna o Int8 ausente como default);
- a ação de remediação não menciona mais `models/model.onnx`.

`tests/test_fallback_telemetry_and_onnx_default.py` foi ajustado para montar o dummy
`model_int8.onnx` (o teste antigo criava `model.onnx` e esperava que ele fosse descoberto).

**Resultado**: `11 passed` nos dois arquivos; o novo teste falhava 3/3 antes da mudança.

## 5. Revalidação (aceite do `IMP-0077`)

### 5.1 `doctor`

`HEALTHY` 5/5, `auto_fixed=0`:
`venv_python`, `onnx_runtime` (1.32.0), `onnx_artifacts` (`model_int8.onnx` + tokenizer),
`mcp_wrapper`, `hooks_priority` — todos `PASS`.

### 5.2 `eval-holdout` nos splits selados

| Split | ONNX | CI95 | ECE | AUC | McNemar vs maioria | Selo 70% |
|---|---|---|---|---|---|---|
| v2 (`test_v2.jsonl`, 41 respondíveis/84) | **92.68%** (38/41) | [82.93%, 100%] | 0.0652 | 0.9857 | `b=17 c=0 p=0.000015` (sig.) | suportado |
| v1 (`test.jsonl`, 20) | **95.00%** (19/20) | [85.00%, 100%] | 0.1076 | 0.9688 | `b=8 c=1 p=0.039062` (sig.) | suportado |

Matriz de confusão: v2 `TP/FP/TN/FN = 21/3/17/0`; v1 `8/1/11/0`. Os números são estáveis
entre execuções e idênticos com ou sem `PYTEST_XDIST_WORKER` (1 thread vs multi-thread).

### 5.3 A limpeza é neutra (prova)

Rodando o eval com a lista **antiga** de candidatos restaurada em runtime
(`model_int8.onnx`, `model.onnx`, `qwen_int8_onnx/model.onnx`) os resultados são exatamente
os mesmos: `38/41` no v2 e `19/20` no v1. Como o Int8 é o primeiro candidato e existe, a
remoção dos caminhos CausalLM não altera nenhuma predição.

### 5.4 Drift de evidência pré-existente (registrado, não mascarado)

O `ADR-062 §8` e o [PR-CORP-079](PR-CORP-079.md) registram `37/41` (90.24%) no v2 e `17/20`
(85%) no v1. A medição atual reproduz `38/41` e `19/20`. O split confere com o manifesto
(`07c8d482...`); tokenizer (`3ce4ce37...`) e `config.json` (`68511fed...`) conferem com o
[PR-CORP-079](PR-CORP-079.md); e não há mudança de código de scoring entre `8690c05` (selo do
v2) e `HEAD` (`git diff` vazio em `eval/` e `system_one/`). O hash do **peso ONNX** não foi
registrado no `ADR-062`; portanto não é possível provar que a medição original usou o mesmo
binário (`3221a38f...`). A divergência é anterior a este PR e não é causada pela limpeza; o
`ADR-062 §9` registra os números reproduzíveis e a ressalva. Recomendação: re-basear a tabela
histórica em uma próxima atualização documental, sem reescrever o registro original.

### 5.5 Golden de caracterização pré-existente (corrigido)

O primeiro smoke do Pre-Flight revelou `test_golden_dry_run_pipeline_snapshot` falhando: o
snapshot produzia `test_skills_happy_path` e o golden esperava `test_sysinit_happy_path`. A
bisseção em worktree mostrou a mesma falha **no commit que criou o golden** (`4861dd0`) e em
`809dbda`, `91daab0` e `3b05d59` (main atual), tanto com o Int8 presente quanto num worktree
sem o artefato (fallback heurístico). O prompt, o `refiner.py` (mesmo blob) e as instruções
são idênticos; ONNX e heurística produzem `skills` de forma determinística. O valor `sysinit`
não era reproduzível com o código commitado — provável resíduo da máquina/worktree onde foi
gerado (o `models/model_int8.onnx` é gitignored e não existe em worktrees/CI).

Correção: regeneração deliberada via `CORP_UPDATE_GOLDEN=1`, alterando **somente**
`tests/golden/run_pipeline_dry_run.json` (`test_files`: `sysinit` → `skills`). O teste passa
3/3 com o Int8 presente e 1/1 num worktree sem o modelo, comprovando que o golden deixou de
depender do artefato local. Nenhum código de produção foi alterado por essa correção.

### 5.6 CI: line endings do selo dos splits (corrigido)

O CI Linux falhou em `tests/test_split_v2_manifest.py` (3 testes) ao hashear os splits
selados: o manifesto foi selado sobre os bytes CRLF do checkout Windows (`07c8d482...` no v2,
`9ba2f06c...` no v1), enquanto o checkout Linux produz LF (`f200b29c...` / `b7704d4e...`).
O problema é pré-existente — o run da `main` em `3b05d59` também está vermelho — e não tem
relação com a limpeza. Correção: `.gitattributes` fixa
`data/repo_splits/*.jsonl text eol=crlf`, garantindo o mesmo checkout em Windows/Linux sem
alterar o selo nem os hashes registrados. `git ls-files --eol` confirma `i/lf w/crlf` e os
5 testes de `test_split_v2_manifest.py` passam.

## 6. Encerramento do `IMP-0025` (`ADR-023`)

| Entrega | Evidência |
|---|---|
| DTOs `AnticipationStep`/`AnticipationPlan` | `models/orchestration.py` |
| `ProactiveAnticipator` | `orchestrator/anticipator.py` |
| 5 hooks de ciclo de vida | `session_start`, `proactive_advisor`, `pre_tool_security_guard`, `post_tool_auto_healer`, `session_turnover_gate` mapeados em `.agents/hooks.json` |
| Git hooks locais | `.git/hooks/pre-commit` e `pre-push` com o marcador `CORP-PIPELINE`; instalador em `scripts/install_git_hooks.py` |
| Testes de hooks/adapters/wiring | **60 passed** (`test_hook_resilience_and_rule_triggers`, `test_reality_audit_and_fail_closed_hooks`, `test_harness_adapters`, `test_opencode_wiring`) |
| Pre-Flight | `audit --wiring --strict` + `audit --reality` no gate final |

## 7. Risco, Blast Radius & Rollback

- **Blast radius**: `system_one/nli_runtime.py`, `eval/holdout.py`, um teste ajustado, o teste
  novo, o golden de caracterização regenerado, `.gitattributes` (eol dos splits) e
  documentação. Nenhum peso, threshold ou semântica de decisão alterada.
- **Rollback**: `git revert` do commit; os artefatos locais podem ser reobtidos da origem
  Qwen/zip externo, se necessário (o Int8 vivo não foi tocado).
- **Reachability/Wiring**: nenhum módulo novo; a auditoria estrita segue como gate.

## 8. Checklist

- [x] TDD RED → GREEN (3 testes novos + 1 ajustado)
- [x] `doctor` HEALTHY 5/5
- [x] `eval-holdout` v2/v1 revalidado e limpeza comprovadamente neutra
- [x] `IMP-0077` e `IMP-0025` promovidos no backlog
- [x] `state.md` e `ADR-062 §9` atualizados
- [x] Golden de caracterização regenerado e hermetizado (com e sem o modelo local)
- [x] CI: splits selados com checkout CRLF estável (falha pré-existente na `main`)
- [x] Pre-Flight final (audit --strict **811 passed**, smoke **588**, Ruff 0, Mypy 0, Secrets 0, Wiring PASS)
