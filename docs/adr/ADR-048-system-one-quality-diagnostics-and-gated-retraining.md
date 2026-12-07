# ADR-048: Qualidade do Sistema 1 — Diagnóstico Instrumentado (AUC/Matriz/Brier), Alinhamento Treino×Avaliação & Retreino Condicionado

- **Status**: Accepted / Implemented (Fases A+B; Gate 1 aprovado pelo usuário em 2026-12-06; merged `PR #58` / `533b589`)
- **Data**: 2026-12-06
- **Ticket / Melhoria**: candidato `IMP-0056` (registro no backlog após aprovação)
- **Autores**: Corp-Pipeline Master Orchestrator
- **Plano**: [PLAN-IMP-0056](docs/plans/PLAN-IMP-0056-system-one-quality.md)

---

## 1. Contexto & Problema

O `ONNXNLIDecisionEngine` sobre `models/model_int8.onnx` é o motor padrão de decisão rápida do framework (roteamento de agentes, risco, triagem de falhas, poda de contexto, juiz do Red Team, segurança de tools e skills). No split congelado de 40 casos (`data/evals/eval_report_20261206T075201Z.json`):

- `onnx`: **42.5%** de acurácia (17/40), **ECE 0.608**;
- `majority`: 30.0%; `heuristic`: 20.0%.

O selo de 70% do `ADR-042` não se reproduz. Mais grave que a acurácia: o bin de confiança `[0.0, 0.1)` do ONNX concentra **11 casos com 81.8% de acerto**, enquanto `[0.1, 0.2)` tem 3 casos com 0% — sinal **anti-correlacionado** com a confiança declarada, sintoma de desalinhamento de protocolo/threshold, não apenas de capacidade limitada.

Fatos adicionais verificados: o harness de eval usa `hypothesis = "Esta alteração introduz alto risco..."` enquanto os pares de treino usam `hypothesis = descrição do rótulo`; `id2label` (`0: contradiction, 1: entailment, 2: neutral`) está mapeado corretamente; somente `onnxruntime` está instalado (sem `torch`/`transformers`/`optimum`/`onnx`), impedindo retreino local; `data/active_learning/` está vazio.

## 2. Requisitos Não-Funcionais

- **Retrocompatibilidade**: extensões de DTO apenas aditivas, com default (DTOs `_FrozenDTO`).
- **Sem mudança silenciosa no loop vivo**: nenhuma alteração de decisão do Sistema 1 sem evidência de eval e aprovação explícita.
- **Honestidade**: quando o ranking for pior que o acaso (`AUC < 0.5`), o relatório deve **dizer isso**, não esconder.
- **Determinismo**: métricas calculadas sem dependências novas (AUC por Mann–Whitney via ordenação, sem `sklearn`).
- **6 elos (ADR-044/047)**: o harness alterado continua alcançável por CLI `eval-holdout` e tool MCP `eval_holdout`.

## 3. Decisão

1. **Diagnóstico instrumentado (Fase A)**: `EngineStats` ganha `true_positive`, `false_positive`, `true_negative`, `false_negative`, `roc_auc`, `brier_score` e `orientation_warning` (preenchido quando `roc_auc < 0.5`); `eval/holdout.py` os calcula a partir de `(probabilidade, predição, esperado)`.
2. **Alinhamento treino×avaliação (Fase B)**: comparar na validação a hipótese atual do eval com a hipótese canônica dos pares de treino, cruzada com threshold 0.5 vs. calibrado (Youden's J), **antes** de consumir o holdout.
3. **Retreino condicionado (Fase C)**: só se `AUC < 0.7` após A/B e com aprovação; treino via `train_system_one_nli_colab.py`, backup `models/model_int8.onnx.bak`, substituição e re-avaliação; manter apenas se os KPIs forem atingidos, senão rollback do artefato.
4. **Semântica viva intacta**: nenhuma mudança em `nli_engine` que altere decisão no loop vivo nesta onda sem decisão explícita pós-evidência.

## 4. Alternativas Consideradas

| Opção | Por que não (agora) |
|---|---|
| Retreino imediato | Não executável no sandbox (stack de treino ausente) e sem evidência de que o problema é capacidade, não protocolo. |
| Apenas recalibração de threshold | Não corrige ranking ruim; só entra como componente se o AUC for utilizável. |
| Ignorar o selo de 70% | Contraria a cultura de verificação honesta do `ADR-046`. |

## 5. Consequências

- **Positivas**: o eval passa a distinguir "sem sinal" de "sinal invertido"; o retreino deixa de ser aposta e passa a ser decisão baseada em AUC; a invariante de concorrência do Red Team vira teste.
- **Negativas / riscos**: extensão de DTO tocada por muitos consumidores (mitigado por defaults); um AUC baixo pode exigir a Fase C, que depende de ambiente externo (Colab/GPU).
- **Rollback**: `git revert` das Fases A/B (sem migração de dados); em C, restaurar o artefato do backup e reexecutar o eval.
- **Blast radius**: `eval/holdout.py`, `models.py` e, se houver mudança de decisão, todo o Sistema 1 (hooks `PreInvocation`, hub MCP, refiner, Red Team, `PreToolUse`, skill router, active learning).

## 6. Evidências & Portões

- Plano `plan_v2` completo com trade-offs, STRIDE, blast radius e KPIs.
- `dialectic` (HIGH, `force_attack`): `VERIFIED` **com `confidence 0.2`** (1/5 eixos) e `[SELF-CERTIFICATION RISK]`; `VULN-001` (CONCURRENCY, CRITICAL) endereçado pelo invariante de `RLock` + imutabilidade e pelo cenário de caos `test_chaos_vuln_001_1`.
- `staff_brief` (HIGH, `system_one`) executado; síntese no plano.
- **Gate 1**: aprovado pelo usuário (A+B) em 2026-12-06.

## 7. Resultados da Execução (Fases A+B)

- **Fase A**: `EngineEvalStats` agora expõe `tp/fp/tn/fn`, `roc_auc`, `brier_score` e `orientation_warning`. No holdout original: ONNX AUC **0.304** e heurística **0.447**, ambos com alerta de sinal invertido; ONNX previu "True" 24× contra 8 rótulos reais.
- **Fase B (causa-raiz)**: o holdout é multi-tarefa e o harness pontuava todos os casos com a pergunta binária de risco. Restrito aos casos respondíveis, o ONNX atinge **AUC 0.969 e 90%** no holdout de 20 casos de risco (validação: AUC 0.942, 95.2%), contra 60% do baseline de maioria. `run_default_evaluation` passou a avaliar apenas casos respondíveis e a reportar `excluded_non_applicable`.
- **Decisão revisada**: com AUC alto, o retreino (Fase C original) deixa de ser justificado; o problema remanescente é **calibração** (ECE 0.596). Calibração Platt/isotônica na validação e eventual mudança de threshold exigem nova aprovação explícita (invariante de semântica viva).
- **Fase D (2026-12-07) — o ECE de 0.596 era um defeito de métrica**: `_evaluate_engine` pareava `P(entailment)` com o **acerto da decisão**, então um acerto previsto `False` com `p=0.02` contava como confiança `0.02` e gerava erro `0.98`. Corrigido em `eval/holdout.py`: ECE usa a confiança da **classe efetivamente emitida**; `roc_auc` e `brier_score` usam `P(positivo)` contra o **rótulo verdadeiro** (nunca contra acerto). No split congelado: ONNX **ECE 0.148** (antes 0.596), **AUC 0.927**, **Brier 0.121**, sem `orientation_warning`; a heurística passa a exibir **AUC 0.313** com alerta legítimo de sinal invertido. TDD em `tests/test_holdout.py` (3 testes novos + 2 reescritos, RED→GREEN, `14/14`; 31/31 nos arquivos de eval relacionados).
- **Fase E (2026-12-07) — Platt/isotônica avaliadas, não adotadas**: na validação (`n=21`), 5-fold CV: ECE cru `0.098` → Platt `0.116` (log-loss `0.221`→`1.405`) / isotônica `0.095` (log-loss `2.63`); fit na validação e teste no holdout também piorou Brier/log-loss. Com `n≈20` o ajuste de calibrador é estatisticamente vazio e não há ganho consistente — **decisão: não calibrar**; revisitar apenas com split maior.
