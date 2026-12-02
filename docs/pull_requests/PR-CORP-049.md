# PR-CORP-049 -- feat(quality,system_one,cli,mcp,agents): IMP-0048 -- EnvironmentDoctor, Safe-Scope Auto-Remediation & Resolution-First Policy (ADR-041)

> **Branch**: `feat/IMP-0048-environment-doctor-auto-remediation`
> **Base**: `main` (`421b563`)
> **ADR**: `docs/adr/ADR-041-environment-doctor-and-resolution-first-auto-remediation.md`
> **Data**: `2026-12-01`
> **Pre-Flight**: `APPROVED (477/477 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0048` |
| Categoria | `RELIABILITY` / `AUTOMATION` / `TRANSCENDENCE` |
| Título | `EnvironmentDoctor`, Auto-Remediação em Escopo Seguro (`msvc-runtime` / DLLs) & Política `Resolution-First` |
| ADR | `ADR-041` |
| Branch | `feat/IMP-0048-environment-doctor-auto-remediation` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Pytest | PASS | `477 passed in 95.60s` (`.venv\Scripts\pytest -q`) -- `EXIT=0` |
| Ruff check | PASS | `All checks passed!` -- `EXIT=0` |
| Ruff format | PASS | `208 files already formatted` -- `EXIT=0` |
| Mypy | PASS | `0 issues` (`116 source files`) -- `EXIT=0` |
| Secret Scanner | PASS | `0 secrets` -- `EXIT=0` |
| CLI Wiring Audit | PASS | `52/52` módulos conectados (`0` órfãos) -- `EXIT=0` |

## 3. Resumo das Mudanças

- **Motor `EnvironmentDoctor` & Contratos (`src/corporate_engineer/quality/doctor.py`, `telemetry/fallback.py`, `models.py`)**: 4 novos contratos `_FrozenDTO` (`RemediationScope`, `DoctorCheckStatus`, `DoctorCheckResult`, `EnvironmentDoctorReport`), extensão retrocompatível `AnticipationPlan.doctor_summary`, helper idempotente `register_windows_dll_directories()` sob `RLock` e loop fechado `Probe -> Remediate (SAFE_LOCAL) -> Re-Verify -> Circuit Breaker` (cache em processo).
- **Resolução Real de `onnxruntime` no Windows Sandbox (`pyproject.toml`, `system_one/nli_engine.py`)**: extra `[onnx]` inclui `msvc-runtime>=14.40; sys_platform == 'win32'`, permitindo `import onnxruntime 1.32.0` nativamente na `.venv` sem alterar `C:\Windows\System32`; `ONNXNLIDecisionEngine` preenche `position_ids` / `past_key_values.*` e detecta cabeças `CausalLM` não calibradas (`config.json` / `>1000` logits) com fallback explícito.
- **Auto-Wiring Completo (`cli/commands/quality.py`, `cli/{parser,main}.py`, `mcp/server.py`, `anticipator.py`, `hooks_runner.py`, `prompt/refiner.py`, `.agents/rules/corp-pipeline-orchestrator.md`)**: subcomando `corporate-engineer doctor [--fix] [--no-cache]`, 9ª ferramenta MCP read-only `env_doctor` (`mutating=False`), exportação em `__all__`, tag `ENV:...` em `PreInvocation` e invariante `Resolution-First`.

## 4. Evidência Shift-Left TDD

- **RED**: `tests/test_doctor.py` (`6 failed` antes da implementação).
- **GREEN**: `477/477 PASS` na suíte completa e `52/52` módulos wired no `CapabilityWiringAuditor`.
