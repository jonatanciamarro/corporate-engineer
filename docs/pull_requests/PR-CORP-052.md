# PR-CORP-052 -- feat(system_one,orchestrator,quality): IMP-0050 -- Sistema 1 Onda 2: Triagem Semântica Híbrida, Poda AST/MCP, Juiz Red Team NLI & Guarda `PreToolUse` (ADR-043)

> **Branch**: `feat/IMP-0050-system-one-wave2-semantic-triage-and-guards`
> **Base**: `main` (`a4b3b84`, pós-merge `PR #49`)
> **ADR**: `docs/adr/ADR-043-system-one-wave2-hybrid-semantic-triage-and-guards.md`
> **Data**: `2026-12-03`
> **Pre-Flight**: `APPROVED (495/495 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0050` (Onda 2 do Sistema 1) |
| Categoria | `QUALITY` / `SECURITY` / `EFFICIENCY` |
| Título | Triagem Semântica Híbrida de Falhas, Poda AST/MCP, Juiz Red Team NLI e Guarda `PreToolUse` |
| ADR | `ADR-043` |
| Branch | `feat/IMP-0050-system-one-wave2-semantic-triage-and-guards` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Pytest | PASS | `495 passed in 213.46s` (`.venv\Scripts\python.exe -m pytest -q`) -- `EXIT=0` |
| Ruff check | PASS | `All checks passed!` -- `EXIT=0` |
| Ruff format | PASS | `217 files already formatted` -- `EXIT=0` |
| Mypy | PASS | `0 issues` (`120 source files`) -- `EXIT=0` |
| Secret Scanner | PASS | `0 secrets` -- `EXIT=0` |
| CLI Wiring Audit | PASS | `53/53` módulos conectados, `0` órfãos -- `EXIT=0` |
| Teste da Onda 2 | PASS | `tests/test_system_one_wave2_semantic_triage.py` -- `8 passed` |

## 3. Resumo das Mudanças (delta sobre `origin/main` `a4b3b84`)

- **Contratos Imutáveis (`src/corporate_engineer/models.py`)**:
  - `FailureActionDecision` e `ContextPruningReport` recebem `engine_name` e `fallback_reason`, propagando a origem da decisão (`fast-guard`, `onnx`, `heuristic-fallback`) sem quebrar consumidores existentes.
- **Roteador Semântico Completo (`src/corporate_engineer/system_one/router.py`)**:
  - `triage_failure()`: Fast-Guard determinístico para timeouts/erros de rede e quebras de teste/build, com `decide_choice` sobre `FAILURE_POLICIES` (`retry`, `dispatch_tdd`, `dispatch_build`, `rollback`) apenas em tracebacks ambíguos.
  - `prune_context()`: match léxico de símbolos AST como Fast-Guard + `semantic_rerank` seletivo.
  - `judge_red_team_finding()` e `classify_tool_safety()`: juízo NLI de vulnerabilidade não mitigada e de risco destrutivo/exfiltração, com fallback conservador explícito.
- **Poda Semântica no Hub MCP (`src/corporate_engineer/mcp/hub.py`)**:
  - `MCPEnterpriseHub(router=...)` re-ranqueia ferramentas via Sistema 1 somente quando o score léxico máximo é `0` e há mais de uma ferramenta; a inferência ocorre **fora** do `RLock` (snapshot thread-safe), preservando o invariante de concorrência.
- **Acoplamento Seletivo (`orchestrator/adversarial.py`, `orchestrator/anticipator.py`, `prompt/refiner.py`, `quality/tool_security_guard.py`)**:
  - `AdversarialRedTeam(router, enable_semantic_judge)` filtra falsos positivos quando o plano já descreve a mitigação; `router`/`enable_semantic_judge` ganharam defaults em nível de classe para manter funcionais subclasses que não chamam `super().__init__()` (test doubles e colaboradores injetados).
  - `ProactiveAnticipator` injeta o `router` no `ContextAwarePromptRefiner` e usa `assess_risk()` seletivo apenas em prompts ambíguos fora do fast-path.
  - `evaluate_tool_security()` mantém `CanonicalSecretScanner` + `_DANGEROUS_COMMAND_PATTERNS` como bloqueios hard incondicionais e adiciona camada semântica complementar (nunca sobrepõe um hard block).
- **Dataset & CLI (`system_one/dataset.py`, `system_one/repo_extractor.py`, `cli/commands/system_one.py`)**:
  - Quatro novos conjuntos de templates (`FAILURE_TRIAGE_TEMPLATES`, `RED_TEAM_JUDGE_TEMPLATES`, `TOOL_SAFETY_TEMPLATES`, `PRUNING_TEMPLATES`) com classes balanceadas, geradores dedicados e `export_dataset(include_wave2=True)`.
  - `RepoDatasetExtractor.to_nli_pairs()` passa a emitir pares NLI para `failure_triage`, `red_team_judge`, `tool_safety` e `context_pruning`.
  - Novos modos em `decide --mode`: `failure`, `tool-safety`, `red-team-judge`, `prune-context`.
- **Artefatos de Modelo & Higiene (`models/config.json`, `.gitignore`)**:
  - `models/config.json` atualizado para o Cross-Encoder NLI `DebertaV2ForSequenceClassification` com `id2label` explícito (`contradiction`/`entailment`/`neutral`), consumido por `ONNXNLIDecisionEngine`.
  - `models/tokenizer.json` passa a ser tratado como artefato local de modelo (mesma política de `models/*.onnx`), evitando versionar `8.6 MB` de tokenizer sem os pesos correspondentes.
- **Testes Shift-Left TDD (`tests/test_system_one_wave2_semantic_triage.py`)**:
  - `8` testes cobrindo triagem híbrida, poda semântica com `RLock`, juiz Red Team anti-falso-positivo, guarda semântica que nunca flexibiliza hard blocks, roteamento seletivo no `Refiner`/`Anticipator`, geradores de dataset e os 4 novos modos da CLI.

## 4. Invariantes Preservados

1. **Zero-Trust**: decisão semântica nunca rebaixa um bloqueio determinístico de segredo ou comando destrutivo.
2. **Latência**: caminhos inequívocos permanecem no Fast-Guard (`< 2 ms`), sem carregar ONNX.
3. **Concorrência**: nenhuma inferência neural ocorre sob `RLock` no `MCPEnterpriseHub`.
4. **Retrocompatibilidade**: construtores preservam defaults seguros (`router=None`, `enable_semantic_judge=False`) e DTOs permanecem `_FrozenDTO`.

## 5. Riscos & Mitigações

- *Falso negativo por erro do SLM*: mantido hard block determinístico antes de qualquer camada neural.
- *Latência em `PreInvocation`*: NLI acionado apenas em ambiguidade real (score léxico `0`, traceback sem keyword, risco ambíguo).
- *Regressão em subclasses/test doubles*: defaults de classe em `AdversarialRedTeam` + suíte completa verde (`495/495`).

## 6. Checklist de Entrega

- [x] ADR-043 versionado (`Gate 1` aprovado em sessão anterior)
- [x] Shift-Left TDD (`8` testes da onda, `495/495` na suíte completa)
- [x] Ruff `0` / Format `0` / Mypy `0` / Secrets `0` / Wiring `53/53`
- [x] Backlog atualizado (`IMP-0050` -> `IMPLEMENTED`)
- [x] `state.md` atualizado com métricas e próximos passos
- [ ] Push da branch e criação do PR
