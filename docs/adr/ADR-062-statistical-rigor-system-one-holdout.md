# ADR-062: Rigor Estatístico do Holdout do Sistema 1 (`IMP-0074`)

- **Status**: Aceito (Gate 1 aprovado em 2026-12-12; `IMP-0074` implementado)
- **Data**: 2026-12-12
- **Ticket / Melhoria**: `IMP-0074` (onda de qualidade do Sistema 1, `state.md` item 12)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Evidência

Medição atual no split congelado (`data/repo_splits/test.jsonl`, SHA-256 `9ba2f06c...`, 40 casos / 20 respondíveis):

| Engine | Accuracy | ECE | Acertos |
|---|---|---|---|
| ONNX (DeBERTa-v2 cross-encoder Int8) | **85.0%** | 0.148 | 17/20 |
| Majority baseline | 60.0% | 0.400 | 12/20 |
| Heuristic | 40.0% | 0.460 | 8/20 |

Problemas honestos:
1. **n = 20** é pequeno: 85% é 17 acertos; um intervalo de confiança de 95% tem largura enorme e o selo de 70% (`ADR-042`) é um ponto estimado sem incerteza declarada.
2. **Sem teste pareado**: não há evidência de que ONNX > maioria seja estatisticamente significativo (diferença de 5 acertos em 20).
3. **Registro desatualizado**: `state.md` ainda cita `42.5%` vs `30%` (números pré-`ADR-048`, quando o harness pontuava casos não-aplicáveis com a pergunta binária errada).

## 2. Requisitos Alinhados (`grill-me_v2`, 2026-12-12)

1. Determinístico e stdlib-only (sem `numpy`/`scipy` no harness de eval).
2. Retrocompatível: campos novos dos DTOs com default; nenhum campo/construtor existente quebra.
3. Não alterar modelo, threshold, calibração nem o split congelado (qualquer desses exige nova aprovação).
4. Reportar incerteza e significância junto dos números já existentes.

## 3. Opções Consideradas & Decisão

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: bootstrap CI da accuracy + McNemar exato pareado vs maioria + veredito explícito do selo | Mostra incerteza real e significância; 100% local; sem tocar no modelo | Report cresce um pouco; bootstrap precisa de seed fixo | **Proposta** |
| **B**: só intervalo de Wilson | Fechado, simples | Sem teste pareado; não responde "ONNX é melhor que maioria?" | Rejeitada como suficiência |
| **C**: split v2 maior | Reduz incerteza de verdade | Muda o SHA congelado e a comparabilidade; requer novo baseline | Adiada (próxima onda) |
| **D**: retreino/calibração | Pode elevar a acurácia | Exige GPU/rede externa; calibração exige aprovação explícita (ADR-048) | Bloqueada no sandbox |

## 4. Decisão & Contratos

Novos DTOs `_FrozenDTO` em `models/eval.py` (aditivos, com defaults):

```python
class PairedComparison(_FrozenDTO):
    engine: str
    baseline: str
    engine_only_correct: int = 0  # b: engine acerta e baseline erra
    baseline_only_correct: int = 0  # c: baseline acerta e engine erra
    discordant_pairs: int = 0
    p_value: float = 1.0
    significant: bool = False  # p_value < 0.05


class SealVerdict(_FrozenDTO):
    engine: str = "onnx"
    target: float = 0.70
    point_estimate: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    claimed: bool = False  # point_estimate >= target
    statistically_supported: bool = False  # ci_low >= target
```

Extensões aditivas:
- `EngineEvalStats`: `accuracy_ci_low: float | None = None`, `accuracy_ci_high: float | None = None`.
- `EvalReport`: `comparisons: list[PairedComparison] = []`, `seal: SealVerdict | None = None`.

Implementação em `eval/holdout.py`:
- `_bootstrap_accuracy_ci(correct_flags, iterations=2000, seed=42)` — percentil 2.5/97.5, `random.Random(seed)`.
- `_mcnemar_exact(b, c)` — binomial exato bilateral com `math.comb`, `p = min(1.0, 2 * Σ_{k≤min(b,c)} C(n,k) / 2^n)`.
- `_paired_comparisons(engine_correct: dict[str, list[bool]], baseline="majority_baseline")`.
- `_seal_verdict(stats, target=0.70)`.

Exposto em: `eval-holdout` (CLI), tool MCP read-only `eval_holdout` e `tests/test_holdout.py`.

## 5. Consequências, Blast Radius & Rollback

- **Positivas**: o selo passa a ter incerteza explícita; melhora/regressão vira teste pareado, não eyeball.
- **Negativas / Riscos**: bootstrap com seed é determinístico mas sensível ao número de iterações (fixado e testado); `n=20` continua pequeno (o campo `statistically_supported` dirá "não" honestamente).
- **Blast Radius**: `models/eval.py`, `eval/holdout.py`, `cli/commands/evaluation.py`, `mcp/tool_handlers.py`, `tests/test_holdout.py`.
- **Rollback**: campos novos têm default (`None`/lista vazia) e não alteram o comportamento existente; `git revert` simples.

## 6. Follow-ups

- Split v2 maior (Opção C) e calibração/threshold mediante aprovação explícita.
- Correção do número histórico no `state.md` (parte desta entrega).

## 7. Referências

- `ADR-042` (NLI dual e selo), `ADR-046` (eval harness calibrado), `ADR-048` (diagnóstico do Sistema 1), `ADR-061` (programa estrutural)

## 8. Implementação do Split v2 (2026-12-12, `IMP-0075`)

`data/repo_splits/test_v2.jsonl` = `val.jsonl` + `test.jsonl` deduplicados e ordenados
deterministicamente (**84 casos, 41 respondíveis**), selado em `split_v2_manifest.json`
(SHA-256 `07c8d482...`, hashes das fontes, `v1_frozen_sha256` e caveat de contaminação).
O v1 permanece intacto e comparável.

| Engine | Accuracy | CI95 | ECE |
|---|---|---|---|
| ONNX | **90.24%** (37/41) | [80%, 98%] | 0.076 |
| Majority | 51.22% (21/41) | [37%, 66%] | 0.488 |
| Heuristic | 51.22% (21/41) | [37%, 66%] | 0.372 |

McNemar ONNX × maioria: `b=17 c=1 p=0.0001` (**significativo**); selo de 70%:
`claimed=True` e `statistically_supported=True`. A dúvida em n=20 era falta de poder
estatístico, não falta de sinal. Ressalva: `val.jsonl` pode ter informado seleção de
modelo/calibração (`ADR-048`) — o v2 mede estabilidade pareada; o veredito limpo de
generalização continua no v1.

## 9. Revalidação pós-limpeza (2026-12-12, `IMP-0077`)

Após remover os candidatos CausalLM de `_DEFAULT_MODEL_CANDIDATES` e apagar
`models/model.onnx` + `models/generation_config.json` (zip já ausente), o harness foi
reexecutado sobre os mesmos splits selados e o `models/model_int8.onnx` local
(sha256 `3221a38f...`; a medição original do §8 não registrou o hash do peso):

| Split | ONNX | CI95 | ECE | AUC | McNemar vs maioria |
|---|---|---|---|---|---|
| v2 (`test_v2.jsonl`, 41 respondíveis/84) | **92.68%** (38/41) | [82.93%, 100%] | 0.0652 | 0.9857 | `b=17 c=0 p=0.000015` (sig.) |
| v1 (`test.jsonl`, 20) | **95.00%** (19/20) | [85.00%, 100%] | 0.1076 | 0.9688 | `b=8 c=1 p=0.039062` (sig.) |

Os números são estáveis entre execuções e idênticos com a lista antiga de candidatos
restaurada em runtime, provando que a limpeza é neutra. A divergência em relação à tabela do
§8 (`37/41` e `17/20`) é **pré-existente** e não atribuída à limpeza: o split (`07c8d482...`),
o tokenizer (`3ce4ce37...`) e o `config.json` (`68511fed...`) conferem com o
manifesto/[PR-CORP-079](../pull_requests/PR-CORP-079.md), e não houve mudança de código de
scoring entre `8690c05` e `HEAD` (`git diff` vazio em `eval/` e `system_one/`). O hash do peso
ONNX não foi registrado na medição original, então não é possível provar que o binário era o
mesmo; a hipótese mais provável é diferença de artefato/ambiente na medição histórica. A
tabela do §8 é mantida como registro histórico; esta seção registra os números reproduzíveis e
a necessidade de re-baseline documental.

## 10. Holdout limpo v3 pós-selo (2026-12-22, `IMP-0122`)

O v2 combina `val` + `test` e pode ter informado seleção (§8). O v3 foi selado exclusivamente
com commits posteriores a 2026-12-12 (`--since=2026-12-13 --no-merges`), excluindo grupos que
tocaram `eval/`, `models/`, `data/repo_splits`, runtime/calibração do NLI e os `ADR-062/063`,
com prova de disjunção por `source_group` e conteúdo contra v1/v2
(`data/repo_splits/split_v3_manifest.json`, SHA-256 `bb6b82eb...`, 70 linhas / 35 respondíveis).

| Engine | Accuracy | CI95 | ECE | AUC | McNemar vs maioria |
|---|---|---|---|---|---|
| ONNX | **68.57%** (24/35) | [51.43%, 82.86%] | 0.1819 | 0.8276 | `b=4 c=9 p=0.2668` (n.s.) |
| Majority | 82.86% (29/35) | [68.57%, 94.29%] | 0.1714 | n/a | -- |
| Heuristic | 17.14% (6/35) | [5.71%, 31.43%] | 0.6369 | 0.4655 | `b=6 c=29 p=0.0001` (sig. contra) |

Selo de 70%: `claimed=False`, `statistically_supported=False` (ponto 68.57%, `ci_low` 51.43%).

**Decisão**: nenhuma mudança de modelo, calibração ou threshold (exige nova aprovação, §2).
O v3 é pequeno (n=35) e desbalanceado (maioria "False"), então a accuracy é dominada pela classe
majoritária; a AUC 0.83 mostra sinal de ranking mesmo assim. O selo de 70% fica **não
suportado** no único split imune a seleção até aqui, e a diferença v2 (92.68%) × v3 (68.57%) é a
evidência mais forte até agora de que o v2 estava otimista por contaminação de seleção.
Próximo passo natural (requer aprovação): retreino/recalibração com dados pós-selo ou um split
maior e estratificado.
