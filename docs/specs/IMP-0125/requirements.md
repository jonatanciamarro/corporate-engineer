# Requisitos — IMP-0125 (SDD Formal / Rastreabilidade)

Fonte: `docs/adr/ADR-069-sdd-formal-rastreabilidade-requisitos.md` + `docs/plans/PLAN-IMP-0125-sdd-formal.md`.

- REQ-IMP-0125-01: O checker reporta BLOCK quando um requisito definido na spec n?o possui cita??o em `tests/**/*.py` (calibrado IMP-0127; era WARN no piloto).
- REQ-IMP-0125-02: O checker reporta BLOCK quando um teste cita um ID `REQ-*` inexistente na spec do IMP (calibrado IMP-0127).
- REQ-IMP-0125-03: O checker reporta BLOCK quando um ID de requisito est? duplicado em `requirements.md` (calibrado IMP-0127).
- REQ-IMP-0125-04: O checker reporta BLOCK quando qualquer ficheiro da spec cont?m segredo/credencial.
- REQ-IMP-0125-05: Sem `docs/specs/`, o checker ? no-op (zero viola??es `spec-traceability`).
- REQ-IMP-0125-06: O checker reporta BLOCK quando a spec cont?m caminho absoluto local (calibrado IMP-0127).
- REQ-IMP-0125-07: Os pilotos `IMP-0124` e `IMP-0125` existem e n?o geram viola??es de rastreabilidade no repo real.
- REQ-IMP-0125-08: As skills `corp-pipeline` e `plan_v2` referenciam `docs/specs` (wiring do protocolo SDD).
