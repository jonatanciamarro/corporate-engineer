# Agent Guidelines: Corporate Software Engineer & Corp-Pipeline Master Orchestrator

Repository-wide operating standards and instructions for AI agents working in `corporate-engineer`.

## Architecture & Codebase Map

- `src/corporate_engineer/models/`: Strongly typed Pydantic v2 DTOs split by domain (`base`, `orchestration`, `adversarial`, `quality`, `system_one`, `mcp`, `eval`, `lora`, `telemetry`, `rag`) with the full historical surface re-exported by `__init__.py` (IMP-0072).
- `src/corporate_engineer/mcp/`: MCP client (stdio & SSE) and protocol handling.
- `src/corporate_engineer/orchestrator/`: DAG orchestrator, parallel execution, and graph runtime.
- `src/corporate_engineer/quality/`: Static and runtime quality enforcement (pre-flight).
- `src/corporate_engineer/rag/`: AST indexing and code intelligence (classes, inheritance, calls).
- `src/corporate_engineer/cli.py`: CLI commands (`audit`, `index`, `dag`, `mcp`).
- `tests/`: Pytest suite and Hypothesis property-based tests.
- `docs/adr/`: Formal Architecture Decision Records (ADR).
- `.agents/orchestration/`: Authoritative registries (capabilities, agents, skills, workflows, tools, integrations, improvement backlog).

## Commands (Recommended in Virtual Environment `.venv`)

- Universal Wake-Up (`/sysinit`): `.venv\Scripts\python -m corporate_engineer.cli sysinit --format markdown` (ou workflow `.agents/workflows/sysinit.md` / MCP `sysinit_probe`)
- Run Tests: `.venv\Scripts\pytest` (or `pytest`)
- Run Coverage: `.venv\Scripts\pytest --cov=src --cov-report=term-missing`
- Lint: `.venv\Scripts\ruff check .`
- Format Check: `.venv\Scripts\ruff format --check .`
- Type Check: `.venv\Scripts\mypy .`
- Pre-Flight Secret Scanner: `.venv\Scripts\python .agents/skills/corp-pipeline/scripts/secret_scanner.py .`
- Workers do pre-push (máquinas com pouca RAM): `$env:CORP_PREPUSH_WORKERS=2` antes do `git push` (default `auto`, `IMP-0087`)
- Runbook operacional (incidentes, ambiente quebrado, on-call, legado): [docs/RUNBOOK.md](docs/RUNBOOK.md)

## Standards & Operating Invariants

1. **Corp-Pipeline by Default**: All incoming tasks enter the Corp-Pipeline orchestration loop (Phases 0-6).
2. **Boot Obrigatório (antes da Fase 0)**: Ler `docs/AI_AGENT_GUIDE.md` **antes de qualquer coisa** (antes da Fase 0), depois ler `state.md`, e só então iniciar a Fase 0. Atualizar `state.md` antes de concluir qualquer sessão/item de trabalho.
3. **Shift-Left TDD**: Write a failing test in `tests/` before modifying implementation in `src/`.
4. **Strict Typing & Pydantic v2**: Follow PEP 8 and Python 3.11 idioms with explicit type hints everywhere.
5. **Pre-Flight Mandatory**: Execute `/preflight` and verify 0 errors across all 4 checks before submitting work.
6. **Improvement Governance**: Never apply unsolicited architectural modifications. Present proposals via `[CORP-PIPELINE / IMPROVEMENT DETECTED]` and offer saving to `.agents/orchestration/improvement-backlog.md`.
7. **ADR & Git Conventions**: Create an ADR in `docs/adr/` for significant architectural modifications. Commit using Conventional Commits (`feat:`, `fix:`, `refactor:`, etc.).
8. **Mandatory Remote Push Before PR URL (Always-On)**: The agent must ALWAYS push the branch to `origin` (`git push -u origin <branch>`) BEFORE generating, presenting, or formatting the 1-click GitHub PR URL. A PR creation link must NEVER lead to a GitHub 404.
9. **Auto-Conexão e Potência Máxima Mandatória (Always-On Auto-Wiring)**: Toda nova implementação (módulo, classe, motor ou subcomando) DEVE OBRIGATORIAMENTE ser conectada aos 6 elos da cadeia: contratos Pydantic v2, exportação em `__all__`, exposição em subparser da CLI, mapeamento no Prompt Refiner, verificação no `QualityGateRunner.run_wiring_audit()` e **disparo vivo no loop do agente** (lifecycle hook em `.agents/hooks.json`, tool ativa no `CorporateEngineerMCPServer` ou workflow em `.agents/workflows/`) — módulo de domínio alcançável apenas pela CLI deve ser declarado como `OFFLINE_TOOL` no `DEFAULT_OFFLINE_TOOL_ALLOWLIST` com justificativa. Zero módulos órfãos, desconectados ou de prateleira são tolerados no repositório (`RuntimeReachabilityAudit`, IMP-0052 / ADR-044).


