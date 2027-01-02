# PLAN IMP-0152 - Rastreabilidade SDD/BDD/TDD (REQ <-> teste <-> cenario <-> codigo <-> PR)

## Escopo
- `quality/traceability_matrix.py`: DTOs Pydantic v2 frozen, extracao determinista de
  specs (`docs/specs/*/requirements.md`), testes (`tests/**/*.py`), cenarios BDD
  (`tests/features/*.feature`), arquivos de codigo citados na spec (`src/*.py`) e PR docs
  (`docs/pull_requests/PR-*.md`), com gaps para MEDIUM/HIGH sem teste ou cenario.
- `quality/traceability_contracts.py` + `quality/contract_enforcer.py`: contrato
  `req-traceability` (escopos `docs` e `all`) como BLOCK.
- `cli/commands/traceability.py` + parser/main: comando `traceability` (markdown/json,
  `--ticket`, `--output`), exit 0/1/2 fail-closed.
- Wiring nos 6 elos: export `quality/__init__.py`, refiner dominio `quality`, allowlist
  `OFFLINE_TOOL` justificada, contrato vivo em `audit --contracts`.
- Docs: ADR-077, INDEX de ADRs, SDD `docs/specs/IMP-0152/` (requirements/design/tasks/threats),
  feature BDD + step defs, PR doc `docs/pull_requests/PR-CORP-136.md`.

## Matriz de Trade-offs
| Criterio | A: modulo + CLI + contrato (escolhida) | B: so estender spec_scaffold | C: tool externo |
|---|---|---|---|
| Determinismo offline | alto | alto | baixo (rede/dep) |
| Cobertura REQ/BDD/codigo/PR | completa | parcial | varia |
| Bloqueio MEDIUM/HIGH | CLI exit 1 + contrato BLOCK | mistura responsabilidades | fora do gate |
| Custo de manutencao | baixo (1 modulo + 1 CLI) | medio (relatorio cresce) | alto |
| Testabilidade | alta (funcoes puras) | media | baixa |

## Modelagem de Ameacas (STRIDE)
- **Tampering/Spoofing**: citacao de REQ em `src/`/`docs/` tentando forjar cobertura.
  Mitigacao: apenas `tests/**/*.py` e `tests/features/*.feature` contam; teste de abuso
  dedicado (`THR-IMP-0152-01`).
- **Information Disclosure**: vazamento de path absoluto/conteudo na matriz.
  Mitigacao: apenas caminhos relativos POSIX e nomes de cenario; teste (`THR-IMP-0152-02`).
- **Repudiation**: matriz sem trilha de PR. Mitigacao: coleta de `docs/pull_requests/PR-*.md`
  que mencionem o ticket/REQ.
- **Denial of Service**: scan em diretorios gigantes. Mitigacao: diretorios-alvo fixos e
  leitura tolerante a erro por arquivo.

## Contratos DTO (Pydantic v2, frozen)
- `RequirementTrace`: `req_id`, `ticket`, `spec_path`, `risk_level` (LOW/MEDIUM/HIGH),
  `description`, `tests`, `scenarios`, `source_files`, `pr_refs`, `status`
  (`COVERED` | `GAP` | `NOT_REQUIRED`).
- `TraceabilityGap`: `req_id`, `ticket`, `risk_level`, `reason`.
- `TraceabilityMatrix`: `tickets`, `requirements`, `gaps`, `passed`, `generated_by`.

## Blast Radius e Rollback
- Blast radius: novo modulo `quality/traceability_matrix.py`, novo comando CLI, novo contrato
  em `ContractEnforcer` (`docs`/`all`), exports/refiner/allowlist. Nada altera dados persistidos.
- Rollback: reverter commit/PR; o contrato `req-traceability` deixa de existir e
  `audit --contracts` volta ao conjunto anterior.

## Criterios de Aceite
- Matriz gerada automaticamente ligando REQ <-> teste <-> cenario <-> codigo <-> PR.
- Falha (gap + exit 1 + contrato BLOCK) para requisito MEDIUM/HIGH sem teste nem cenario.
- Exemplo completo no repositorio (spec IMP-0152 + feature + step defs + testes + PR).
- Pre-flight, contratos, wiring e BDD verdes.
