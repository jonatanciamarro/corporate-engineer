# Requisitos — IMP-0124 (Piloto BDD/ATDD) — fixture retroativa

Fonte: `docs/adr/ADR-068-bdd-atdd-corp-pipeline.md`. Spec retroativa só como massa de teste do checker (N1 do grill-me_v2).

- REQ-IMP-0124-01: Tarefas MEDIUM/HIGH usam cenários Gherkin `.feature` (Given/When/Then) como RED executável via `pytest-bdd`.
- REQ-IMP-0124-02: Steps BDD exercitam apenas comportamento público (API), nunca internals; cenário sem binding falha fechado.
- REQ-IMP-0124-03: Tarefas LOW permanecem no fast-path sem `.feature`; wiring por skill/workflow, sem módulo `src/` novo.
