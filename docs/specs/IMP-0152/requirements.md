# IMP-0152 - Rastreabilidade SDD/BDD/TDD (REQ <-> teste <-> codigo <-> PR)

- Risco: MEDIUM
- Fonte: `docs/adr/ADR-077-imp0152-traceability-matrix.md` + `docs/plans/PLAN-IMP-0152-traceability-matrix.md`

- REQ-IMP-0152-01: `build_traceability_matrix` gera matriz deterministica ligando cada REQ-ID de `docs/specs/*/requirements.md` ao risco da spec, testes que o citam em `tests/**/*.py`, cenarios Gherkin em `tests/features/*.feature`, arquivos de codigo `src/**/*.py` citados na spec e docs de PR em `docs/pull_requests/PR-*.md`.
- REQ-IMP-0152-02: Requisito de risco MEDIUM/HIGH sem teste citado e sem cenario BDD falha a matriz (gap + exit code 1 + contrato `req-traceability` BLOCK); requisito LOW sem evidencia nao bloqueia.
- REQ-IMP-0152-03: A CLI `traceability [--workspace] [--ticket] [--format markdown|json] [--output]` e read-only e deterministica, com saida JSON serializavel e Markdown com tabela e gaps; entrada invalida retorna exit code 2.
- REQ-IMP-0152-04: Exemplo completo versionado em `docs/specs/IMP-0152` + `tests/features/imp0152_traceability_matrix.feature` + step defs + testes, coberto pela propria matriz e citado nos testes.
- REQ-IMP-0152-05: Wiring nos 6 elos (DTOs Pydantic v2 frozen no modulo, export em `quality/__init__.py`, subparser/main da CLI, mapeamento no Prompt Refiner, allowlist `OFFLINE_TOOL` justificada, contrato `req-traceability` em `docs`/`all`), sem rede e sem segredos.
- REQ-IMP-0152-06: A saida da matriz expoe apenas caminhos relativos normalizados e nomes de cenario, nunca conteudo de arquivo ou caminho absoluto local; citacoes fora de `tests/` nao satisfazem cobertura.
