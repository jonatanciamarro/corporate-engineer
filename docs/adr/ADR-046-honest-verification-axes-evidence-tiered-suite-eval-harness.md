# ADR-046: Verificação Honesta — Red Team por Eixo Obrigatório com Evidência, Suíte em Tiers & Eval Harness Calibrado

- **Status**: Accepted / Implemented
- **Data**: 2026-12-04
- **Ticket / Melhoria**: `IMP-0054` (Governança & Verificação Honesta)
- **Autores**: Corp-Pipeline Master Orchestrator
- **Branch**: `feat/IMP-0054-honest-verification-and-eval` (derivada de `origin/main` `bbd5287`, pós-merge `PR #52`)
- **Motivação**: revisão cética de tech lead (sessão 2026-12-04) identificou três riscos aceitos pelo usuário: (1) Red Team que só ataca o que o plano admite e `confidence_score` hardcoded; (3) suíte monolítica a 5% do timeout; (4) claims de qualidade (70% vs 42.5%) sem harness reproduzível. O item 2 (CI) ficou refutado: `ci.yml` "Corporate Pre-Flight CI" executa 125 runs verdes, incluindo PRs #51/#52. O item 5 (produto externo / `IMP-0053`) foi postergado por decisão do usuário.

---

## 1. Contexto & Problema

### 1.1. Red Team autocertificado (crítico)
`AdversarialLoopCoordinator.run_dialectical_loop()` atribui `confidence_score=0.98` **fixo** quando o veredito é `VERIFIED`. O `AdversarialRedTeam.attack()` só gera vulnerabilidades quando regexes (`_THREAT_RULES`) casam com o texto do plano — um plano que não menciona "timeout" nunca é atacado no eixo de timeouts. Evidência empírica desta sessão: dois planos reais submetidos retornaram `0 vulnerabilidades`; só após reescrever o prompt para *descrever as falhas* o loop atacou. O selo de 0.98 é, portanto, **autocertificação do autor**, não verificação.

### 1.2. Suíte monolítica no limiar do timeout
`audit --strict` (pre-push) executa a suíte completa com `CORP_TEST_TIMEOUT` default 300s. Medição `--durations=40` (524 testes, 237s local): o top-40 concentra ~190s — todos testes E2E/pipeline que executam pytest aninhado em subprocesso. A suíte completa levou 285.85s na onda anterior e **barrou o push** por timeout. Cada nova onda piora a margem. No CI Linux a suíte roda em 55s — o problema é o gate local, não a suíte.

### 1.3. Claims de ML sem harness
O resultado "70.0% (onnx) vs 42.5% (heurístico)" (ADR-042) vem de um holdout de 40 amostras, avaliado ad-hoc, sem relatório versionado, sem baseline de maioria e sem calibração. Modelos ONNX (600MB+) são gitignored — um clone fresco roda heurístico e a claim não é reproduzível.

---

## 2. Requisitos Não-Funcionais

- **Retrocompatibilidade**: planos legados e testes existentes continuam passando; novos comportamentos são adicionitivos (campos com default, parâmetros opcionais).
- **Determinismo**: nenhum dos três mecanismos depende de rede; o juiz LLM externo é hook injetável (opcional), nunca obrigatório.
- **Honestidade > volume**: nenhum novo selo automático; onde não houver evidência, a confiança **cai** e o relatório declara `unknown`.
- **6 elos (ADR-044)**: módulos novos nascem com tool MCP e/ou modo CLI ativos.

---

## 3. Decisão Arquitetural

### 3.1. Red Team por Eixo Obrigatório com Evidência (`orchestrator/adversarial.py`, `models.py`)

- **Cobertura finita dos 5 eixos** (`CONCURRENCY`, `SPOF`, `PRIVILEGE_MCP`, `NETWORK_TIMEOUTS`, `DATA_INTEGRITY`): o `attack()` passa a produzir um veredito por eixo — `VULNERABLE` (regex casou), `MITIGATED` (sinal de mitigação presente no texto), `NON_APPLICABLE` (justificado por evidência) ou `UNKNOWN` (sem match, sem evidência).
- **`RedTeamAttackReport`** ganha campos aditivos: `axes_report: dict[str, str]`, `axes_unknown: list[str]`, `evidence_sources: list[str]`.
- **Evidência opcional**: `run_dialectical_loop(..., evidence: dict | None = None)` aceita artefatos objetivos (arquivos tocados, ferramentas chamadas, diff stats) que justificam `NON_APPLICABLE`; CLI `dialectic --evidence-from-git` coleta do `git diff`/status real.
- **Confiança derivada de cobertura** (substitui o 0.98 fixo): `confidence = (eixos com veredito definitivo) / 5`, ponderado — eixos `UNKNOWN` derrubam a nota; um plano sem nenhum veredito definitivo **não recebe selo VERIFIED** (vira `HARDEN_REQUIRED` com `bypass_reason` explicando a falta de evidência). Fórmula explícita no relatório (`confidence_formula` no narrative).
- **Juiz externo opcional**: `AdversarialRedTeam(judge_engine=...)` — quando um `SystemOneEngine` externo (ex.: outro modelo via cliente futuro) estiver injetado, os vereditos `MITIGATED`/`VULNERABLE` passam por segundo olho; sem injeção, heurístico com cobertura obrigatória (honesto por construção, não por modelo).

### 3.2. Suíte em Tiers (`pyproject.toml`, `tests/conftest.py`, `quality/gate.py`, `git_hooks_installer.py`)

- Marker `slow` registrado; `tests/conftest.py` aplica `pytest.mark.slow` por lista **explícita e justificada** de arquivos E2E/pipeline (os top-40 da medição: `test_auto_wiring_integrity`, `test_autonomous_runner`, `test_adversarial_dialectical_loop`, `test_hook_resilience_and_rule_triggers`, `test_doctor`, `test_system_one_benchmark`, `test_cli`, `test_runtime_honesty_and_wiring`, `test_complete_pipeline_phases`, `test_connected_e2e_pipeline`, `test_proactive_pipeline`, `test_preinvocation_redteam_and_mcp_dialectic`, `test_surgical_runner`, `test_self_heal_workflow`, entre outros medidos).
- `QualityGateRunner.run_tests(..., marker: str | None = None)` injeta `-m <marker>`; `handle_audit` ganha `--test-marker` (default: full).
- Hook `pre-push` (fonte versionada em `quality/git_hooks_installer.py`) passa a rodar `audit --strict --test-marker "not slow"` com `CORP_TEST_TIMEOUT=900` — smoke gate local; a suíte **full** continua no `ci.yml` (55s no runner), que ganha job espelho `-m slow`.
- Meta: smoke local ≤ 90s com folga de timeout ≥ 3×.

### 3.3. Eval Harness Calibrado (`eval/holdout.py`, `models.py`, `cli/commands/eval.py` ou `system_one`, `mcp/server.py`)

- DTOs `EvalCase`, `CalibrationBin`, `EvalReport` (`_FrozenDTO`): accuracy geral e por `task_type`, baseline majority-class, ECE (expected calibration error) em 10 bins de confiança, contagem de amostras, hash do split.
- `run_holdout_evaluation(engine, split_path, engines=("heuristic", "onnx", "majority"))`: ONNX entra só quando o modelo existe localmente (skip estruturado, nunca falso resultado); seed/ordem determinística.
- Splits: mantém `data/repo_splits/test.jsonl` congelado e adiciona split ampliado gerado com `RepoDatasetExtractor(max_commits=2000)` versionado no repo (splits são texto, não binários).
- Exposição: CLI `corporate-engineer eval-holdout --engines heuristic,majority --format json` + tool MCP read-only `eval_holdout`; relatórios persistidos em `data/evals/` (fora do git) com o resumo impresso no stdout.

---

## 4. Consequências & Riscos

- **Positivas**: selos de verificação passam a ser derivados de cobertura e evidência (não de número fixo); gate local rápido e estável; claims de qualidade do Sistema 1 tornam-se reproduzíveis por qualquer clone.
- **Riscos & Mitigações**:
  - *Falso NON_APPLICABLE*: só é aceito com evidência explícita; sem evidência o eixo fica `UNKNOWN` e derruba a confiança.
  - *Smoke deixando passar regressão E2E*: mitigado pelo job full no CI (que já roda em todos os PRs) + smoke contendo todos os testes unitários (só E2E pesados viram `slow`).
  - *Eval vira vitrine*: relatório inclui baseline majority e ECE — um modelo calibrado ruim fica visível; split congelado com hash impede cherry-picking.
  - *Quebra de testes existentes que assumem 0.98*: fase RED mapeia as asserções e os planos de teste passam a receber evidência mínima explícita quando o teste verifica o selo.

---

## 5. Follow-up pós-merge (PR #53)

Duas fragilidades observadas na validação real foram corrigidas com TDD:

1. **`audit --strict` sem marker usava default de 300s** — a suíte completa leva ~326s localmente, então o comando "puro" falhava por timeout de forma determinística. `handle_audit` passa a usar `DEFAULT_FULL_SUITE_TIMEOUT_SECONDS = 900.0` (mesmo budget do hook `pre-push`) via `resolve_test_timeout(default_timeout=...)`; `CORP_TEST_TIMEOUT` continua com precedência. Regressão coberta por `test_audit_strict_budget_covers_full_suite`.
2. **Hook `proactive_advisor` com timeout de 15s no teste** — o processo leva ~5–7s a frio e estourava sob carga paralela (pytest + audit simultâneos). O teste passa a usar `HOOK_TEST_TIMEOUT_SECONDS = 60.0` (folga ≥ 8× sobre a medição), eliminando o falso negativo sem mascarar falha real do hook.

Ambas são correções de **orçamento de tempo**, não de comportamento: o gate continua estrito e o hook continua sendo executado de verdade. Verificação final: **549/549 PASS** em `368.07s` (full) e **350/350** em `122.48s` (smoke tier).
