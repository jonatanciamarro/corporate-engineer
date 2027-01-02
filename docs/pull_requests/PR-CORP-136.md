# PR-CORP-136 - IMP-0152

## Identificacao da Demanda
- **Ticket / Issue**: `IMP-0152`
- **Titulo**: Rastreabilidade SDD/BDD/TDD (REQ <-> teste <-> cenario <-> codigo <-> PR)
- **Classificacao de Risco/Tier**: `MEDIUM`

## Resumo
- Adiciona `quality/traceability_matrix.py` com DTOs Pydantic v2 frozen (`RequirementTrace`, `TraceabilityGap`, `TraceabilityMatrix`) e funcoes deterministas `build_traceability_matrix` / `render_traceability_markdown`.
- Liga cada REQ-ID a risco, testes citados em `tests/**/*.py`, cenarios Gherkin, arquivos `src/**/*.py` citados na spec e docs de PR; requisitos MEDIUM/HIGH sem teste nem cenario viram gaps.
- Adiciona contrato `req-traceability` (BLOCK) em `ContractEnforcer` escopos `docs`/`all`.
- Adiciona CLI `traceability` (markdown/json, `--ticket`, `--output`, exit 0/1/2) e wiring nos 6 elos.
- Exemplo completo: `docs/specs/IMP-0152/` + feature BDD + step defs + testes + este PR doc.
- Corrige blocker do strict audit em `test_autonomous_runner`: caminho LOW/bypass do Phase 0 agora registra o evento explicito `o-que-voce-faria-skipped`; o contrato aceita o skip ordenado e continua falhando quando mentor ocorre sem advisor nem skip declarado.

## Raciocinio
- **Problema**: *DDs existem em partes (spec scaffold, spec-traceability, BDD na Fase 2), mas falta elo ponta a ponta REQ <-> teste <-> cenario <-> codigo <-> PR e bloqueio para MEDIUM/HIGH sem evidencia.
- **Hipoteses/contexto**: specs versionadas e testes que citam REQ-IDs ja existem; BDD `.feature` identifica ticket/REQ; design/tasks citam `src/`.
- **Opcoes**: (A) modulo dedicado + CLI + contrato `req-traceability`; (B) estender apenas `spec_scaffold`; (C) ferramenta externa. Escolhida (A) por determinismo offline, cobertura completa e reuso no gate.
- **Decisao**: matriz determinista read-only, com regra conservadora: so `tests/` conta como evidencia; MEDIUM/HIGH sem teste ou cenario bloqueia; LOW nao bloqueia.
- **Trade-off**: exige paths relativos e linha `Risco:` na spec; em troca da auditoria mecanica e baixo custo (sem rede/LLM).
- **Testes**: RED inicial (modulo ausente) -> GREEN unitarios + BDD + contrato (ver abaixo).
- **Risco/Rollback**: MEDIUM; rollback = reverter commit/PR (sem migracao de dados).

## Evidencias de Teste
- RED: `pytest tests/test_imp0152_traceability_matrix.py tests/step_defs/test_traceability_matrix_steps.py` -> falha inicial por modulo/CLI ausentes.
- GREEN IMP-0152: `pytest tests/test_imp0152_traceability_matrix.py tests/step_defs/test_traceability_matrix_steps.py -q` => **20 passed**.
- Regressao de contratos/wiring/CLI/structural: conjunto com 17 arquivos (`test_spec_traceability_imp0125`, `test_threat_*`, `test_pr_evidence_imp0133`, `test_imp0144`, `test_traceability_contracts`, `test_contract_enforcer_auto_pipeline`, `test_runtime_honesty_and_wiring`, `test_cli*`, `test_structural_budget`, etc.) => **156 passed in 100.69s**.
- Contrato de fase: `pytest tests/test_phase_contract_auditor.py -q` => **14 passed**, incluindo 4 casos novos para skip declarado, skip ausente, skip fora de ordem e caminho LOW/bypass real.
- Regressao do runner autonomo: conjunto `test_phase_contract_auditor.py`, `test_phase0_order_and_gate_mentor.py`, `test_autonomous_runner.py` e teste temporario de reproducao => **30 passed**; o teste temporario foi removido em seguida.
- BDD: `tests/features/imp0152_traceability_matrix.feature` com step defs executaveis.

## Gates / Pre-Flight
- CI-equivalente: `ruff check src tests` => **All checks passed**.
- Formatacao: `ruff format` aplicado/verificado nos arquivos Python tocados => **unchanged**.
- CI-equivalente: `mypy src` => **Success: no issues found in 122 source files**.
- `secret_scanner.py .` => **PASS**, 0 vazamentos.
- `audit --wiring --strict` => **PASS**: secret scan, auto-wiring e strict test verification da suite completa verde; modulo `traceability_matrix` declarado em `DEFAULT_OFFLINE_TOOL_ALLOWLIST` com justificativa.
- Contratos: auditoria filtrada aos contratos e arquivos deste PR (`req-traceability`, `spec/threat-traceability`, `registry-truth`, `state-sync`, PR-CORP-136 etc.) => **0 violacoes relevantes**. O escopo `--contracts all` continua com baseline legado de PRs antigos (87 violacoes, sobretudo `pr-reasoning`/`pr-evidence` de PRs historicos), sem relacao com IMP-0152.
- Ressalva de baseline: `ruff format --check .` e `mypy .` completo possuem falhas pre-existentes em arquivos de teste nao tocados por este PR; a CI usa `ruff check src tests` e `mypy src`, ambos verdes.

## Seguranca
- Sem rede, sem segredos, sem execucao de comandos externos. Saida usa apenas caminhos relativos normalizados; nenhum conteudo de arquivo e copiado para a matriz.
- Ameacas STRIDE registradas em `docs/specs/IMP-0152/threats.md` com testes de abuso.

## Rollback
- Reverter commit/PR do IMP-0152; o contrato `req-traceability` e a CLI somem sem efeitos persistentes.

## CI
- CI do GitHub Actions: `pre-flight-gate` (ruff, mypy src, secret scan, smoke pytest), `slow-tier`, `coverage-gate` e `windows-smoke`.
- Auto-merge squash habilitado apos abertura do PR; watcher de merge criado para iniciar IMP-0153 automaticamente apos a confirmacao de merge.
- Evidencia local final: `audit --wiring --strict` PASS em 2027-01-02.
