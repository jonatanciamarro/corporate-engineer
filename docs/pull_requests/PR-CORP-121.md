## Resumo

IMP-0138: `run_pipeline` abre `PhaseEventRecorder().capture()`, audita eventos reais antes do Gate 2 via `PhaseContractAuditor`, publica `details["phase_contract"]` e bloqueia (`AUDIT_FAILED`/`GATE_2`) em `VIOLATION`.

- Branch reconstruída sobre `main` (`c8227d5`) para resolver conflitos do PR #166: removidos os commits pré-squash de IMP-0139/IMP-0137 já mergeados; `PR-CORP-119` renumerado para `PR-CORP-121` (conflitava com o doc de turnover); `graph.py`/`graph_phases.py` reaplicados no formato atual.
- `phase_outcomes.py`: helpers `build_initial_run_details` e `phase_contract_violation_report` moram aqui para manter `graph.py` dentro do baseline congelado (1025 LOC) e `graph_phases.py` abaixo de 800 LOC.

## Risco / Tier

- Risco: HIGH
- Tier: HIGH

## Evidencias (RED/GREEN)

- RED: run sem captura perdia eventos / violacao nao bloqueava.
- GREEN: 2 passed em `tests/test_imp0138_phase_contract_runtime.py`; suite alvo (0136/0137/0139/runtime-honesty/golden) verde.

## Gates / Pre-Flight

- `ruff check` e `ruff format` PASS nos arquivos tocados.
- `mypy src` PASS.
- `audit --structure`, `audit --wiring --strict` e `audit --contracts` PASS.
- CI esperada verde: Pre-Flight, Slow Tier, Combined Coverage, Windows Smoke e Self-Healing.

## Rollback

Reverter o commit desta branch; sem migração de dados ou alteração de contrato público fora do orchestrator.
