# PR-CORP-133 — IMP-0148

## Identificacao da Demanda
- **Ticket / Issue**: `IMP-0148`
- **Titulo**: Raciocinio por problema anexado a cada tarefa/PR
- **Classificacao de Risco/Tier**: `MEDIUM`

## Resumo
- Adiciona `quality/reasoning_report.py` (template deterministico de raciocinio: problema, hipoteses, opcoes, decisao, trade-offs, testes, risco/rollback, links ticket/ADR/PR).
- Adiciona CLI `reasoning-report` para gerar o artefato (markdown/json).
- Estende `check_pr_evidence` para exigir secao de raciocinio em PR docs de risco MED/HIGH: WARN em `advisory`, BLOCK em `strict` (contract id `pr-reasoning`).

## Raciocinio
- Problema: decisoes tecnicas se perdem entre sessoes/PRs e ficam dificeis de revisar.
- Hipoteses/contexto: um template curto + gate por risco reduz perda sem burocracia excessiva.
- Opcoes: (A) so secao manual no PR; (B) template gerado por CLI + gate por risco.
- Decisao: (B) template deterministico (`reasoning-report`) + validacao em `pr-evidence` por nivel de risco.
- Trade-off: adiciona uma checagem a mais em PRs MED/HIGH, mas evita PR sem memoria tecnica.
- Testes: `pytest tests/test_imp0148_reasoning_report.py tests/test_pr_evidence_imp0133.py` (9 passed).
- Risco/Rollback: medio; rollback = reverter commit/PR.

## Evidencias de Teste
- RED/GREEN: `pytest tests/test_imp0148_reasoning_report.py tests/test_pr_evidence_imp0133.py -q --no-header -p no:cacheprovider` => 9 passed.
- Regressao: suite de `pr_evidence` existente mantida (4 passed).

## Gates / Pre-Flight
- `ruff check .` => PASS.
- `ruff format --check` (arquivos alterados) => PASS (formatado).
- `mypy` (modulos novos) => PASS.
- `python -m corporate_engineer.cli audit --wiring` => PASS.

## Seguranca
- Sem segredos, sem rede, sem execucao de codigo externo. Template deterministico.

## Rollback
- Reverter commit/PR; gate `pr-reasoning` deixa de ser emitido.

## CI
- Pendente (sera validado no PR).
