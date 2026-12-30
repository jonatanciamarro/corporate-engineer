# IMP-0136 - Tasks (SDD)

1. [x] Gate 1 (ADR-071 + plan_v2 + confirmacao).
2. [x] Criar spec SDD (REQ-IMP-0136-01..06).
3. [ ] RED: testes de fail-closed precoce, executor fake chega Gate 2, dry-run, path traversal, segredo, timeout.
4. [ ] GREEN: contrato DTO/protocolo + adapter OpenCode + wiring CLI/graph.
5. [ ] Refatorar/alinhar testes existentes (`SIMULATED_NO_EXECUTOR` tardio -> fail-closed precoce).
6. [ ] Pre-flight: ruff, mypy, pytest, secret scan, audit --contracts --wiring --strict.
7. [ ] Gate 2 / PR / turnover.
