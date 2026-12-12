# PR-CORP-077 -- docs(adr): IMP-0076 -- Decisão de calibração/threshold do Sistema 1 (ADR-063)

> **Branch**: `docs/IMP-0076-calibration-decision`
> **Base**: `main` (`9a5610d`, pós-merge `PR #97`)
> **ADR**: `docs/adr/ADR-063-system-one-calibration-threshold-decision.md`
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED (audit --strict PASS | 803 tests collected | Ruff 0 | Mypy 0 [182] | Secrets 0 | audit --wiring --strict PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0076` |
| Categoria | `QUALITY` / `EVALUATION` |
| Título | Calibração/Threshold do Sistema 1 -- reavaliação com evidência |
| ADR | `ADR-063` |
| Branch | `docs/IMP-0076-calibration-decision` |
| Risco | `LOW` (decisão documental; nenhum código alterado) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`audit --strict`) | PASS | `803` testes coletados, execução completa PASS |
| Ruff check / format | PASS | `All checks passed!` |
| Mypy | PASS | `0 issues` em `182` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | strict PASS |

## 3. Resumo das Mudanças

1. **`ADR-063` (novo)**: decisão de **não** alterar calibração nem threshold, com o experimento
   completo (5-fold CV determinístico; Platt via gradiente fixo; isotônica via PAV) e números
   em v2/v1.
2. **Evidência principal (v2, n=41)**: bruto `ECE 0.076 / Brier 0.092 / log-loss 0.292 /
   AUC 0.941` vs Platt `0.088 / 0.119 / 0.392 / 0.900` vs isotônica `0.188 / 0.133 / 0.981 / 0.911`.
3. **Threshold**: `t=0.5` é o ótimo de accuracy no v2 (`0.902`); nenhum valor domina.
4. **`state.md`/backlog**: decisão registrada; nenhum código de produção alterado.

## 4. Riscos & Rollback

- **Riscos**: ECE do v1 (`0.148`) permanece; se um novo artefato ONNX for treinado, repetir o experimento.
- **Rollback**: N/A (documentação); `git revert` remove o ADR se necessário.

## 5. Checklist

- [x] Experimento determinístico e reproduzível (métricas do harness oficial)
- [x] Decisão registrada com evidência em duas amostras
- [x] Pre-Flight completo (`audit --strict`)
- [x] `state.md` e backlog atualizados
