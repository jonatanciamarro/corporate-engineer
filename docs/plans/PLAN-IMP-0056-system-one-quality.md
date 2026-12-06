# Plano de Engenharia (`plan_v2`) — Onda de Qualidade do Sistema 1

- **Ticket / Melhoria**: candidato `IMP-0056` (registro formal no backlog apenas após Gate 1)
- **Risco**: `HIGH` (o Sistema 1 decide roteamento, risco, triagem, poda, juiz do Red Team, segurança de tools e skills em todo o loop)
- **Branch proposta**: `feat/IMP-0056-system-one-quality` (derivada de `origin/main` `e1655ef`)
- **Estado**: `PLANO` — **nenhum código/teste será escrito antes da aprovação no Gate 1**

---

## 1. Declaração do Problema & Drivers de Negócio

O Sistema 1 (`ONNXNLIDecisionEngine` sobre `models/model_int8.onnx`) é o motor padrão de decisão rápida do framework: roteia agentes, avalia risco, tria falhas, poda contexto, julga achados do Red Team, classifica segurança de tools e roteia skills. No split congelado de holdout de 40 casos ele marca:

| Engine | Accuracy | ECE | Correto/Previsto |
|---|---|---|---|
| `onnx` | **42.5%** | 0.608 | 17/40 |
| `majority` | 30.0% | 0.700 | 12/40 |
| `heuristic` | 20.0% | 0.643 | 8/40 |

Fonte: `data/evals/eval_report_20261206T075201Z.json` (SHA-256 do split registrado no relatório).

### Evidência de que o problema não é só "modelo fraco"
Na tabela de calibração do ONNX, o bin de confiança `[0.0, 0.1)` concentra **11 casos com 81.8% de acerto**, enquanto o bin `[0.1, 0.2)` tem 3 casos com 0% de acerto. Um modelo que acerta 82% quando diz "0.02 de confiança" tem sinal **anti-correlacionado** com a confiança declarada — isso é sintoma de desalinhamento (protocolo de inferência/threshold), não apenas capacidade limitada.

### Outros fatos verificados
- `eval/holdout.py` monta o par NLI como `premise = instructions + caso`, `hypothesis = "Esta alteração introduz alto risco estrutural ou de segurança."`; os pares de treino (`data/repo_splits/train_nli_pairs.jsonl`) usam `hypothesis = descrição do rótulo` (ex.: `"fix: Correção de bug..."`). **Desalinhamento entre distribuição de treino e de avaliação é hipótese aberta.**
- `config.json` declara `id2label = {0: contradiction, 1: entailment, 2: neutral}` e o engine resolve `entail=1, contra=0` corretamente → o mapeamento de índices não é o suspeito primário.
- Apenas `onnxruntime` está instalado (`torch`, `transformers`, `optimum`, `onnx`, `sklearn` ausentes) → **retreino/export local não é possível neste sandbox**.
- `data/active_learning/` está vazio → retreino com active learning não tem corpus ainda.
- O selo de 70% do `ADR-042` não se reproduz neste split.

### KPIs de sucesso
1. `onnx` ≥ `majority + 10 p.p.` no split congelado **e** num split novo de ~100 casos.
2. `ROC-AUC ≥ 0.75` (ranking confiável) e `ECE ≤ 0.15`.
3. Relatório de eval com matriz de confusão, AUC, Brier e alerta explícito quando `AUC < 0.5` (sinal invertido).
4. Zero regressão na suíte (560+ testes) e zero mudança silenciosa de semântica no loop vivo.

---

## 2. Matriz de Trade-offs de Arquitetura

| Critério | Opção A — Diagnóstico-primeiro *(recomendada)* | Opção B — Retreino-primeiro | Opção C — Só recalibração de threshold |
|---|---|---|---|
| **Arquitetura** | Instrumentar o harness de eval (AUC/matriz/Brier/alerta de orientação) + experimento de alinhamento do par NLI; decidir retreino só com evidência | Instalar stack de treino / usar Colab com corpus ampliado e re-exportar ONNX | Escolher threshold no split de validação (Youden's J) sem tocar no modelo |
| **Executável neste sandbox** | ✅ Sim (`onnxruntime` basta) | ❌ Não (sem torch/transformers/onnx; exige Colab ou instalação pesada) | ✅ Sim |
| **Custo** | Baixo | Alto (GPU/tempo + novos artefatos de centenas de MB) | Baixíssimo |
| **Ganho potencial** | Alto se o defeito for de protocolo; delimita o retreino com honestidade | Alto (teto real do modelo) mas não mensurável antes | Médio (não corrige ranking ruim) |
| **Risco de regressão no loop vivo** | Baixo (só diagnóstico; nenhuma mudança de decisão) | Médio-alto (troca o artefato que decide tudo) | Médio (muda comportamento de roteamento globalmente) |
| **Tolerância a falhas** | Alta (mudanças aditivas em DTOs com defaults) | Média (rollback do artefato necessário) | Média |

**Decisão recomendada**: **A** como onda principal, incorporando **C** apenas se o AUC mostrar ranking utilizável, e mantendo **B** como fase condicionada a evidência (pós-A) e a decisão explícita no Gate 1.

---

## 3. Contratos Formais & DTOs (Shift-Left)

Extensões **aditivas** em `models.py` (todos os campos com default → retrocompatível com DTOs congelados `_FrozenDTO`):

```python
class EngineStats(_FrozenDTO):
    engine_name: str
    accuracy: float = 0.0
    ece: float = 0.0
    predicted: int = 0
    correct: int = 0
    calibration: list[CalibrationBin] = []
    # IMP-0056 (aditivos, default preserva o contrato atual):
    true_positive: int = 0
    false_positive: int = 0
    true_negative: int = 0
    false_negative: int = 0
    roc_auc: float | None = None
    brier_score: float | None = None
    orientation_warning: str | None = None  # preenchido quando roc_auc < 0.5
```

- **Erros**: sem novos códigos; `roc_auc`/`brier_score` ficam `None` quando o engine não produz probabilidades (ex.: `majority`).
- **Contrato MCP**: a tool `eval_holdout` continua read-only e devolve o mesmo `EvalReport` serializado; campos novos são opcionais no payload.

---

## 4. Modelagem de Ameaças (STRIDE) & Red Team

| Ameaça | Avaliação |
|---|---|
| **Spoofing** | Não aplicável: avaliação offline determinística, sem identidade ou autenticação. |
| **Tampering** | Mitigado: integridade do split já é travada por SHA-256 registrado no relatório; nenhuma escrita no split. |
| **Repudiation** | Mitigado: todo relatório é persistido com timestamp e nomes de engine em `data/evals/` (git-ignored). |
| **Information Disclosure** | Mitigado: split e relatórios não contêm segredos (Pre-Flight secret scan obrigatório antes do commit); `data/` é git-ignored. |
| **Denial of Service** | Mitigado: avaliação limitada a 40–100 casos, inferência em batch, sem loops ilimitados. |
| **Elevation of Privilege** | Não aplicável: sem operações privilegiadas; o artefato ONNX é lido apenas. |

**Invariante estrutural central**: nenhuma mudança desta onda pode alterar a decisão do Sistema 1 no loop vivo sem (a) evidência de eval documentada e (b) aprovação explícita. A Fase A é estritamente observacional.

### Resultado do `dialectic` (Red Team + Transcendência, risco HIGH, `force_attack`) — 2026-12-06
- **Veredito**: `VERIFIED` com **`confidence_score = 0.2`** (cobertura de eixos `1/5`) e aviso explícito do próprio motor: `[SELF-CERTIFICATION RISK]`. Tratar como **pass de heurística**, não como prova.
- **`VULN-001` (CONCURRENCY, CRITICAL)**: "threads/workers concorrentes sem isolamento ou sincronização reentrante". Análise: no escopo desta onda, o avaliador é somente-leitura e a sessão ONNX é protegida por `RLock` no engine; ainda assim, o cenário deve ser testado, não assumido.
- **Transcendência aplicada**: invariante *"todo acesso concorrente a estado compartilhado deve ser protegido por `threading.RLock()` e estruturas imutáveis"* (`residual_risk = LOW`), com `CHAOS-001` → cenário TDD `test_chaos_vuln_001_1`.
- **Eixos `UNKNOWN` (4)** e disposição manual:
  | Eixo | Disposição neste plano |
  |---|---|
  | `DATA_INTEGRITY` | Mitigado: split só-lido, SHA-256 no relatório; teste de coerência da matriz. |
  | `FAULT_TOLERANCE` | Mitigado: DTOs aditivos com default + rollback documentado. |
  | `NETWORK_TIMEOUTS` | Não aplicável na Fase A (sem rede); o ONNX roda local em batch. |
  | `PRIVILEGE_MCP` | Mitigado: tool `eval_holdout` permanece read-only. |

**Cenário de caos obrigatório na Fase A**: avaliação concorrente (8 threads) sobre o mesmo engine deve ser determinística, sem vazamento de sessão e sem corrupção de resultado (`test_chaos_vuln_001_1`).

### Staff brief (`staff_brief`, domínio `system_one`, risco HIGH)
- **Analogia**: *checklist pré-voo + inspetor de fiação* — o motor pode ligar, mas só decola se sensores e fios estiverem conferidos (aqui: `pytest`, `ruff`, `mypy`, `secret_scanner`, `audit --wiring`).
- **Abordagem adotada**: Shift-Left TDD + portões estáticos, protegendo o invariante *"contratos verificáveis, zero segredos expostos e zero módulos órfãos"*.
- **Defesa Star (resumo)**: ao tratar qualidade do Sistema 1, recusamos "testar só no final" e "ignorar wiring/tipos"; resultado é verificação determinística antes do merge.
- **Perguntas de acompanhamento da banca**: (1) como evitar acoplamento excessivo de uma suíte Shift-Left à implementação? (2) cobertura de linha vs mutation testing para confiar em testes gerados por IA?

---

## 5. Estratégia de Rollback & Blast Radius

- **Blast Radius**:
  - `eval/holdout.py` → CLI `eval-holdout`, tool MCP `eval_holdout`, testes de eval.
  - `models.py` (`EngineStats`) → todos os consumidores de DTO (defaults preservam compatibilidade).
  - Qualquer alteração futura em `nli_engine.py` (threshold/decisão) → **todo** o Sistema 1: hooks `PreInvocation`, `MCPEnterpriseHub`, `ContextAwarePromptRefiner`, juiz do Red Team, `PreToolUse`, `SystemOneSkillRouter`, `SystemOneActiveLearningRecorder`.
- **Rollback cirúrgico**:
  1. Fase A: `git revert <range>` — DTOs têm defaults, sem migração de dados.
  2. Fase C (se executada): restaurar `models/model_int8.onnx` a partir de backup versionado fora do git (`models/model_int8.onnx.bak`) e reexecutar `eval-holdout` para confirmar retorno aos números anteriores.
  3. Nenhum estado persistido é corrompido: relatórios são arquivos novos em `data/evals/`.

---

## 6. Roteiro Cirúrgico de Execução

### Fase A — Diagnóstico instrumentado *(executável agora)*
1. `tests/test_holdout.py`: testes RED exigindo matriz de confusão coerente (`tp+fp+tn+fn == predicted`), AUC calculado e `orientation_warning` preenchido quando `AUC < 0.5`; mais `test_chaos_vuln_001_1` (avaliação concorrente em 8 threads determinística, sem corrupção).
2. `src/corporate_engineer/models.py`: campos aditivos em `EngineStats`.
3. `src/corporate_engineer/eval/holdout.py`: calcular `tp/fp/tn/fn`, `roc_auc` (Mann-Whitney via ordenação, sem sklearn) e `brier_score`.
4. Executar `eval-holdout` no split congelado e registrar o AUC real → **ponto de decisão**.

### Fase B — Alinhamento do protocolo de avaliação
5. Experimento documentado: reconstruir a hipótese exatamente no formato dos pares de treino (templates de `RepoDatasetExtractor.to_nli_pairs`) e comparar matriz `{par antigo, par canônico} × {threshold 0.5, threshold calibrado}` na validação (`val.jsonl`) antes de tocar no holdout.
6. Se houver ganho sem mudança de produção, atualizar o harness de eval para o par canônico e documentar no ADR.

### Fase C — Retreino *(condicionada a: AUC < 0.7 após A/B e aprovação no Gate 1)*
7. `train_system_one_nli_colab.py` com corpus ampliado (`RepoDatasetExtractor(max_commits=2000)`), export int8, backup do artefato atual, substituição e re-eval. Manter só se os KPIs forem atingidos; caso contrário, rollback do artefato.

### Fase D — Governança
8. `ADR-048` (status proposto → accepted), `state.md`, `improvement-backlog.md`, `PR-CORP-056`.

---

## 7. Síntese Pedagógica & Defesa Staff (`staff-mentor`)

> Preenchida com o resumo do `staff_brief` na execução do Gate 1.

---

## 8. Resultados (Fases A e B executadas)

### Fase A — diagnóstico instrumentado
`eval-holdout` passou a reportar matriz de confusão, AUC de orientação e Brier. No split congelado original:

| Engine | Acc | AUC | Brier | tp/fp/tn/fn |
|---|---|---|---|---|
| onnx | 42.5% | **0.304** ⚠ | 0.543 | 7/17/15/1 |
| heuristic | 20.0% | 0.447 ⚠ | 0.579 | 8/32/0/0 |
| majority | 30.0% | n/a (confiança constante) | n/a | — |

Os dois engines dispararam `orientation_warning` (confiança anti-correlacionada com acerto). A matriz mostrou que o ONNX previa "True" 24× contra 8 rótulos reais → suspeita de protocolo, não de capacidade.

### Fase B — alinhamento do protocolo (causa-raiz)
O `test.jsonl` é **multi-tarefa** (20 risco + 10 classificação de commit + 10 roteamento), mas o harness aplicava a pergunta binária de risco a **todos** os 40 casos e comparava com rótulos como `"feat"`/`"architect"` — impossíveis de acertar. O teto teórico era 50%.

Experimentos controlados (apenas casos `target=risk_assessment`):

| Conjunto | Casos | AUC @0.5 | Acc @0.5 | Hipótese canônica (AUC/Acc) |
|---|---|---|---|---|
| val | 21 | 0.942 | 95.2% | 0.990 / 95.2% |
| test (holdout) | 20 | **0.969** | **90.0%** | 0.948 / 80.0% |

**Correção aplicada**: `run_default_evaluation` avalia risk engines e o baseline de maioria somente em casos respondíveis (`metadata.target in {None, risk_assessment}`) e reporta `excluded_non_applicable`. Resultado honesto no holdout: **onnx 85%** (ECE 0.596), maioria 60%, heurística 40%.

### Conclusão & decisão pendente
- A acurácia e o AUC **batem os KPIs** (≥ maioria+10 p.p. e AUC ≥ 0.75). A hipótese de retreino perdeu força.
- O **ECE 0.596** indica probabilidades descalibradas → próximo passo é **calibração** (Platt/isotônica na validação, artefato versionado) com mudança de threshold apenas mediante aprovação explícita (invariante desta onda).
