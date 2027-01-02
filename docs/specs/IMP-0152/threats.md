# Threats (STRIDE) - IMP-0152

Fonte: `docs/adr/ADR-077-imp0152-traceability-matrix.md` + `docs/plans/PLAN-IMP-0152-traceability-matrix.md`.

- THR-IMP-0152-01: **Tampering/Spoofing** - citar um REQ-ID em `src/` ou `docs/` poderia forjar cobertura sem teste executavel. Mitigacao: a matriz so conta citacoes em `tests/**/*.py` e cenarios em `tests/features/*.feature`; teste de abuso garante que citacao fora de `tests/` nao satisfaz e gera gap.
- THR-IMP-0152-02: **Information Disclosure** - a matriz poderia expor caminho absoluto local ou conteudo de arquivo (ex.: segredo em comentario). Mitigacao: saida expoe apenas paths relativos POSIX e nomes de cenario; teste garante que `tmp_path` absoluto e conteudo do arquivo nao aparecem na saida.
