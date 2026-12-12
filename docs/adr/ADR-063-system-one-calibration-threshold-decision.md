# ADR-063: Calibração e Threshold do Sistema 1 -- Decisão de Não Alterar (`IMP-0076`)

- **Status**: Aceito (2026-12-12)
- **Data**: 2026-12-12
- **Ticket / Melhoria**: `IMP-0076` (onda de qualidade do Sistema 1, `state.md` item 12)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Evidência

O `ADR-048 §7` concluiu, com `n=21`, que Platt/isotônica não traziam ganho consistente e que mudar threshold exigiria aprovação explícita. Com o corpus v2 selado (`ADR-062 §8`, `n=41` respondíveis) e ECE bruto de `0.076`, a decisão foi reavaliada com mais poder estatístico.

Experimento determinístico (read-only, sem alterar o modelo):
- Scores do `ONNXNLIDecisionEngine` sobre os casos respondíveis de `test_v2.jsonl` (`n=41`) e `test.jsonl` (`n=20`).
- 5-fold CV determinística (`index % 5`) para Platt (`sigmoid(a·logit(p)+b)`, gradiente descendente fixo) e isotônica (PAV).
- Métricas: ECE, Brier, log-loss e AUC -- as mesmas do harness (`eval/holdout.py`).
- Varredura de threshold `t ∈ {0.3..0.7}` sobre a probabilidade bruta.

### v2 (`n=41`)

| Variante | ECE | Brier | Log-loss | AUC |
|---|---|---|---|---|
| **Bruto (atual)** | **0.076** | **0.092** | **0.292** | **0.941** |
| Platt (CV) | 0.088 | 0.119 | 0.392 | 0.900 |
| Isotônica (CV) | 0.188 | 0.133 | 0.981 | 0.911 |

### v1 (`n=20`)

| Variante | ECE | Brier | Log-loss | AUC |
|---|---|---|---|---|
| **Bruto (atual)** | 0.148 | **0.121** | **0.368** | **0.927** |
| Platt (CV) | 0.186 | 0.158 | 0.627 | 0.802 |
| Isotônica (CV) | **0.113** | 0.155 | 2.913 | 0.859 |

### Varredura de threshold (v2, probabilidade bruta)

| `t` | Accuracy | Precision | Recall |
|---|---|---|---|
| 0.3 | 0.878 | 0.833 | 0.952 |
| 0.4 | 0.878 | 0.833 | 0.952 |
| **0.5** | **0.902** | 0.870 | 0.952 |
| 0.6 | 0.878 | 0.864 | 0.905 |
| 0.7 | 0.854 | **0.895** | 0.810 |

## 2. Opções Consideradas

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: manter probabilidades brutas e threshold 0.5 | Melhor em todas as *proper scoring rules*; zero mudança de semântica viva | ECE de 0.148 no v1 | **Aceita** |
| B: ativar Platt | Simples | Piora ECE/Brier/log-loss/AUC no v2 e no v1 | Rejeitada |
| C: ativar isotônica | Melhora ECE no v1 | Log-loss explode (2.9) e piora no v2; overfit clássico com n pequeno | Rejeitada |
| D: mover threshold | -- | 0.5 já é o ótimo em accuracy no v2; outros valores só trocam recall por precisão | Rejeitada |

## 3. Decisão

Não alterar o modelo, a calibração nem o threshold:
- As probabilidades brutas do artefato atual ficam como estão.
- O threshold de decisão permanece `0.5`.
- Reavaliar somente se `n` crescer substancialmente ou um novo artefato for treinado.

## 4. Consequências, Blast Radius & Rollback

- **Positivas**: decisão com evidência em duas amostras; nenhum risco de regressão na semântica viva; o ECE bruto no v2 (0.076) já é adequado.
- **Negativas / Riscos**: o ECE no v1 (0.148) permanece; se o modelo for retreinado, esta decisão deve ser revisitada.
- **Blast Radius**: nenhum código de produção alterado -- apenas este ADR, `state.md` e backlog.
- **Rollback**: N/A (decisão documental).

## 5. Follow-ups

- Se um novo artefato ONNX for produzido (GPU externa), repetir o experimento antes de qualquer mudança de threshold.
- Avaliar a inclusão do experimento como subcomando `decide --mode calibration` se voltar a ser necessário.

## 6. Referências

- `ADR-042` (selo), `ADR-046` (harness), `ADR-048 §7` (primeira avaliação), `ADR-062` (rigor estatístico e split v2)
