# Threats (STRIDE) — IMP-0128 (Threat/Abuse-Driven pilot)

Fonte: `docs/standards/dd-taxonomy-matrix.md` (IMP-0127) + proposta IMP-0128.

- THR-IMP-0128-01: **Tampering/Repudiation** — um agente poderia forjar "cobertura" de ameaça citando o ID `THR-*` fora de `tests/` (ex.: em `src/` ou docs), fazendo o checker considerar a ameaça mitigada sem teste executável. Mitigação: o checker só aceita citações em `tests/**/*.py`; abuso-case testa que citação fora de `tests/` não satisfaz a rastreabilidade.
- THR-IMP-0128-02: **Information Disclosure** — um arquivo `threats.md` poderia vazar segredo/credencial. Mitigação: `_scan_spec_safety` aplica BLOCK (reuso do contrato spec-traceability). Coberto pelo teste de contrato que injeta token fake.
