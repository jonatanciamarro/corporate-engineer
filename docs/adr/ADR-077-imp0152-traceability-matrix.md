# ADR-077: Matriz de rastreabilidade REQ <-> teste <-> cenario <-> codigo <-> PR (IMP-0152)

- **Status**: Aceito (Gate 1 confirmado pelo usuario em 2027-01-02 para a fila aprovada IMP-0152..0155)
- **Data**: 2027-01-02
- **Relacionado**: IMP-0152, ADR-068 (BDD/ATDD), ADR-069 (SDD formal), IMP-0130 (spec-scaffold), IMP-0140 (BDD na Fase 2)

## Contexto
`spec_scaffold` (IMP-0130), o contrato `spec-traceability` (IMP-0125/0127) e o `bdd_tdd_details` (IMP-0140) cobrem partes da rastreabilidade: REQ -> teste e descoberta de `.feature`. Falta um elo unico e auditavel ligando REQ <-> teste <-> cenario BDD <-> arquivo de codigo <-> PR, com falha explicita para requisitos MEDIUM/HIGH sem evidencia.

## Decisao
- Novo modulo `quality/traceability_matrix.py` com DTOs Pydantic v2 frozen (`RequirementTrace`, `TraceabilityGap`, `TraceabilityMatrix`) e funcoes deterministas `build_traceability_matrix` e `render_traceability_markdown`.
- Regra de cobertura: requisito MEDIUM/HIGH exige ao menos teste citado em `tests/**/*.py` ou cenario em `tests/features/*.feature`; LOW sem evidencia nao bloqueia (`NOT_REQUIRED`). Citacoes fora de `tests/` nunca contam.
- CLI `traceability` (`--workspace`, `--ticket`, `--format markdown|json`, `--output`) read-only; exit code 0 = matriz PASS, 1 = gaps, 2 = erro de entrada.
- Contrato `req-traceability` em `traceability_contracts.py` + `ContractEnforcer` (escopos `docs` e `all`) reutiliza a mesma matriz como BLOCK.
- Wiring nos 6 elos: DTOs no modulo, export em `quality/__init__.py`, subparser/main, dominio `quality` do Prompt Refiner, allowlist `OFFLINE_TOOL` justificada (renderer read-only alcancavel via CLI/contrato) e contrato vivo em `audit --contracts`.

## Alternativas consideradas
- **A (escolhida)**: modulo dedicado + CLI + contrato `req-traceability`. Reusa `spec_scaffold` como inspiracao, mas separa relatorio read-only da regra de bloqueio.
- **B**: estender apenas `spec_scaffold.SpecScaffoldReport`. Mistura scaffold (stub/elos) com matriz multi-fonte (BDD/PR/codigo) e dificulta evolucao.
- **C**: ferramenta externa de traceabilidade. Adiciona dependencia/rede e quebra o padrao offline/deterministico do repositorio.

## Ameacas (STRIDE) e mitigacoes
- **Tampering/Spoofing**: citacao forjada de REQ fora de `tests/` nao pode satisfazer cobertura. Mitigacao: scanner restrito a `tests/**/*.py` e `tests/features/*.feature`; teste de abuso garante gap.
- **Information Disclosure**: saida nao pode copiar conteudo de arquivos nem caminhos absolutos. Mitigacao: matriz expoe apenas caminhos relativos normalizados (POSIX) e nomes de cenario; teste garante ausencia de path absoluto.
- **DoS/limites**: leitura de arquivos limitada a `docs/specs`, `tests` e `docs/pull_requests`, com erro ignorado por arquivo (fail-closed vira gap, nunca PASS silencioso).

## Consequencias
- Requisitos MEDIUM/HIGH passam a ter bloqueio mecanico tanto na CLI (`traceability`) quanto em `audit --contracts`.
- O proprio IMP-0152 serve de exemplo completo versionado (`docs/specs/IMP-0152`, feature BDD, step defs, testes e PR doc).
- Baixo custo: leitura local deterministica, sem rede/LLM; specs LOW permanecem sem overhead de bloqueio.

## Rollback
Reverter o commit/PR do IMP-0152 remove o modulo, a CLI, o contrato `req-traceability` e o exemplo; nenhum dado persistente e migrado.
