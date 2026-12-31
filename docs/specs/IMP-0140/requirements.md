# IMP-0140 ? BDD/ATDD execut?vel na Fase 2

- REQ-IMP-0140-01: Em MEDIUM/HIGH, a Fase 2 (TDD) descobre `.feature` aplic?vel via spec_scaffold read-only e inclui o cen?rio BDD no alvo RED/`test_files`.
- REQ-IMP-0140-02: Em MEDIUM/HIGH sem `.feature` aplic?vel, registra warning expl?cito em `details["bdd"]` sem bloquear o run.
- REQ-IMP-0140-03: Em LOW, a Fase 2 segue o fast-path sem exigir BDD.
