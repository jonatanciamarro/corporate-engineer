# PR-CORP-134 — IMP-0149

## Identificacao da Demanda
- **Ticket / Issue**: `IMP-0149`
- **Titulo**: Modo Aprendizado (quiz pos-tarefa, glossario, erros comuns)
- **Classificacao de Risco/Tier**: `MEDIUM`

## Resumo
- Adiciona `orchestrator/learning_engine.py` para gerar relatorio pos-tarefa deterministico: quiz 3-5 perguntas (baseado em sinais do diff/tarefa), glossario filtrado apenas por termos detectados, e erros comuns por tipo de mudanca.
- CLI `learn` com `--task`, `--diff/--diff-file`, `--reveal` (gabarito ocultavel), `--format` md/json.
- Wiring em parser/main/orchestrator `__init__`/refiner/wiring allowlist.

## Raciocinio
- Problema: resolver tarefa nao garante aprendizado; junior precisa de feedback guiado.
- Hipoteses/contexto: perguntas baseadas no diff/tarefa real sao mais uteis que quiz generico.
- Opcoes: (A) quiz estatico; (B) quiz deterministico por heuristica de sinais do diff/tarefa.
- Decisao: (B) heuristica deterministica (sem LLM/rede), com gabarito ocultavel.
- Trade-off: menos "inteligente" que LLM, mas deterministico, testavel e seguro.
- Testes: `pytest tests/test_imp0149_learning_engine.py` (3 passed).
- Risco/Rollback: medio; rollback = reverter commit/PR.

## Evidencias de Teste
- RED/GREEN: `pytest tests/test_imp0149_learning_engine.py -q --no-header -p no:cacheprovider` => 3 passed.

## Gates / Pre-Flight
- `ruff check` (arquivos alterados) => PASS.
- `ruff format` (arquivos alterados) => PASS.
- `mypy` (modulos novos) => PASS.
- `python -m corporate_engineer.cli audit --wiring` => PASS.

## Seguranca
- Sem segredos, sem rede, sem LLM. Analise local de texto.

## Rollback
- Reverter commit/PR.

## CI
- Pendente (sera validado no PR).
