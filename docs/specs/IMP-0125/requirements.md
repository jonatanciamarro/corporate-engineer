# Requisitos — IMP-0125 (SDD Formal / Rastreabilidade)

Fonte: `docs/adr/ADR-069-sdd-formal-rastreabilidade-requisitos.md` + `docs/plans/PLAN-IMP-0125-sdd-formal.md`.

- REQ-IMP-0125-01: O checker reporta WARN quando um requisito definido na spec não possui citação em `tests/**/*.py`.
- REQ-IMP-0125-02: O checker reporta WARN quando um teste cita um ID `REQ-*` inexistente na spec do IMP.
- REQ-IMP-0125-03: O checker reporta WARN quando um ID de requisito está duplicado em `requirements.md`.
- REQ-IMP-0125-04: O checker reporta BLOCK quando qualquer ficheiro da spec contém segredo/credencial.
- REQ-IMP-0125-05: Sem `docs/specs/`, o checker é no-op (zero violações `spec-traceability`).
- REQ-IMP-0125-06: O checker reporta WARN quando a spec contém caminho absoluto local.
- REQ-IMP-0125-07: Os pilotos `IMP-0124` e `IMP-0125` existem e não geram violações de rastreabilidade no repo real.
- REQ-IMP-0125-08: As skills `corp-pipeline` e `plan_v2` referenciam `docs/specs` (wiring do protocolo SDD).
