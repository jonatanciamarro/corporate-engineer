# PR-CORP-055 -- feat(orchestrator,eval,quality): IMP-0054 -- Verificação Honesta: Red Team por Eixo com Evidência, Suíte em Tiers & Eval Harness (ADR-046)

> **Branch**: `feat/IMP-0054-honest-verification-and-eval`
> **Base**: `main` (`bbd5287`, pós-merge `PR #52`)
> **ADR**: `docs/adr/ADR-046-honest-verification-axes-evidence-tiered-suite-eval-harness.md`
> **Data**: `2026-12-04`
> **Status**: `MERGED` ([PR #53](https://github.com/jonatanciamarro/corporate-engineer/pull/53), merge commit `94a6d75`)
> **Pre-Flight**: `APPROVED (smoke 348/348 em 85.33s; full 547/547 em 325.90s na recuperação de 2026-12-06)`
> **Follow-up**: `ADR-046 §5` — `audit --strict` com budget de 900s e teste do `proactive_advisor` com timeout de 60s ([PR #54](https://github.com/jonatanciamarro/corporate-engineer/pull/54))

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0054` (Verificação Honesta) |
| Categoria | `GOVERNANCE` / `QUALITY` / `RELIABILITY` |
| Título | Red Team por Eixo Obrigatório com Evidência, Suíte em Tiers & Eval Harness Calibrado |
| ADR | `ADR-046` |
| Branch | `feat/IMP-0054-honest-verification-and-eval` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Smoke tier (pre-push) | PASS | `348 passed in 85.33s` (`pytest -m "not slow"`) — antes: full 285–331s a 5% do timeout |
| Full suite | PASS | `547/547 passed in 325.90s` (local, 2026-12-06); CI Linux mantém a suíte completa + job espelho `slow-tier` |
| Ruff check / format | PASS | `All checks passed!` / `236 files already formatted` |
| Mypy | PASS | `0 issues` (`132 source files`) |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / reachability | PASS | `45` módulos: `24 LIVE_HOOK` + `13 LIVE_MCP` + `8 OFFLINE_TOOL`; zero CLI-only/órfão/allowlist podre |
| Dialética (Gate 1) | VERIFIED | 3 vulns (2 CRITICAL + 1 HIGH) transcendidas; residual `LOW`; CHAOS-001..003 |

## 3. Resumo das Mudanças (delta sobre `origin/main` `bbd5287`)

### 3.1. Red Team por Eixo Obrigatório com Evidência (`orchestrator/adversarial.py`, `models.py`)

- **Fim da autocertificação**: `confidence_score=0.98` hardcoded **eliminado**; a confiança agora é `0.2 × eixos com veredito definitivo` (cobertura dos 5 eixos sobre o re-ataco final).
- **`attack()` produz veredito finito por eixo** (`CONCURRENCY`, `FAULT_TOLERANCE`, `PRIVILEGE_MCP`, `NETWORK_TIMEOUTS`, `DATA_INTEGRITY`): `VULNERABLE` (regex), `MITIGATED` (juiz), `NON_APPLICABLE` (evidência), `UNKNOWN` (sem match e sem evidência — derruba a confiança).
- `RedTeamAttackReport` + `axes_report` / `axes_unknown` / `evidence_sources` (aditivos); `re_verify` e `_build_refinement_report` propagam a cobertura das rodadas.
- **Aviso de autocertificação**: selo `VERIFIED` com cobertura < 0.4 carrega `[SELF-CERTIFICATION RISK: cobertura X/5]` no narrative — honestidade sem quebrar contratos de bypass operacional.
- **Juiz independente injetável**: `AdversarialRedTeam(judge_engine=...)` — segundo olho que pode rebaixar regex hits para `MITIGATED` (hook pronto para o cliente LLM externo).
- **Evidência objetiva**: `collect_git_evidence()` lê o working tree real e só justifica `NON_APPLICABLE` para eixos fora do escopo tocado; CLI `dialectic --evidence-from-git`.
- **Efeito prático medido**: planos neutros agora retornam `confidence 0.0` com 5 eixos `UNKNOWN` (antes: `VERIFIED 0.98` sem atacar nada).

### 3.2. Suíte em Tiers (`pyproject.toml`, `tests/conftest.py`, `tests/suite_tiers.py`, `quality/gate.py`, `git_hooks_installer.py`, `.github/workflows/ci.yml`)

- Marker `slow` aplicado automaticamente aos **20 arquivos E2E/pipeline medidos** (`pytest --durations=40`: ~190s dos 237s locais).
- `run_tests(marker=...)` + `audit --strict --test-marker "not slow"`; pre-push versionado roda **smoke (348 testes, 85.3s)** com `CORP_TEST_TIMEOUT=900` explícito.
- CI: job existente mantém a suíte **full**; novo job `slow-tier` espelha os E2E (55s no runner Linux).

### 3.3. Eval Harness Calibrado (`eval/holdout.py`, `models.py`, `cli/commands/evaluation.py`, `mcp/server.py`)

- `run_holdout_evaluation()` / `run_default_evaluation()`: accuracy por engine, **baseline majority-class sempre incluído**, **ECE em 10 bins** (`CalibrationBin`), split congelado com SHA-256; filtro `engines=` valida nomes desconhecidos com erro duro (nunca skip silencioso).
- ONNX entra **apenas** quando os pesos locais existem; caso contrário, `skipped_engines["onnx"]` com motivo estruturado — nunca resultado fabricado.
- CLI `corporate-engineer eval-holdout [--engines heuristic,onnx] [--split ...]` persiste o relatório em `data/evals/` (git-ignored) e imprime o caminho; tool MCP read-only `eval_holdout` (19 specs no catálogo, 18 read-only) retorna o mesmo contrato sem escrever.
- **Evidência no split congelado (40 casos, 2026-12-06)**: ONNX `42.5%` (ECE `0.608`) vs majority baseline `30.0%` (ECE `0.700`) vs heurístico `20.0%` (ECE `0.643`) — a claim antiga de 70% não se reproduz neste split, exatamente o ponto do harness.
- Auto-wiring completo: `tests/test_holdout.py` + `tests/test_evaluation.py` dedicados (contrato do `CapabilityWiringAuditor`), domínio `evaluation` no `PromptRefiner`, `__all__` no pacote `eval` e em `cli/commands/__init__`.

## 4. Invariantes Preservadas

1. **Retrocompatibilidade**: `VERIFIED` continua dependendo de `is_blocked` (contrato de bypass operacional mantido — a honestidade vive na confiança derivada + aviso explícito).
2. **Determinismo**: juiz externo é opcional e injetável; sem rede em nenhum caminho novo.
3. **Least-privilege**: `eval_holdout` e `skill_route`/`active_learning_report` read-only.
4. **DTOs imutáveis**: novos contratos `_FrozenDTO`; campos aditivos com default.

## 5. Checklist de Entrega

- [x] ADR-046 versionado; Gate 1 aprovado; dialética com 3 vulns transcendidas
- [x] Shift-Left TDD: 25 testes novos (RED confirmado antes da implementação), incluindo chaos
- [x] Pre-Flight: Ruff 0, Format 0, Mypy 0, Secrets 0, smoke 348/348 em 85.33s, full 547/547, wiring estático + strict reachability PASS
- [x] Turnover: `IMP-0051` → `VERIFIED` (`PR #52`); `IMP-0054` → `IMPLEMENTED` (`state.md` + `improvement-backlog.md`)
- [x] Push da branch e criação do PR: https://github.com/jonatanciamarro/corporate-engineer/pull/53
