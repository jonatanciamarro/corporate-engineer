# ADR-074: Phase-contract audit no run real (IMP-0138)

- **Status**: Aceito (Gate 1 confirmado)
- **Data**: 2026-12-30
- **Relacionado**: IMP-0138

## Contexto
`PhaseEventRecorder` so gravava quando `capture()` ativo, mas `run_pipeline` nao abria captura; `PhaseContractAuditor` so rodava em probes sinteticos (`audit --phases`). Violacoes de ordem/ausencia nao bloqueavam o run real.

## Decisao
- Envolver o loop do `run_pipeline` em `with PhaseEventRecorder().capture() as phase_events:` (single `with` junto ao span de telemetria) e guardar em `self._phase_events`.
- Antes do Gate 2 (`run_gate_2_phase`), auditar eventos capturados com `PhaseContractAuditor` e publicar `details["phase_contract"]`.
- VIOLATION bloqueia: retorna terminal `RunExecutionStatus.AUDIT_FAILED` / `final_phase=GATE_2` com warning explicito. PASS / sem captura (probes antigos) segue fluxo normal.
- Mantidos probes sinteticos de diagnostico.

## Consequencias
- Ordem de fases vira runtime check real no caminho `cli run`/API.
- Runs que param antes do Gate 2 nao sao penalizados por eventos parciais (rules baseadas em presenca).
