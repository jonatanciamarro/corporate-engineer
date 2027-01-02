# Índice de Architecture Decision Records

> Gerado por `scripts/generate_adr_index.py`; não edite manualmente.
> Regenere com `python scripts/generate_adr_index.py` (`--check` reprova drift no teste).

| ADR | Título |
|---|---|
| ADR-001 | [Arquitetura do Engenheiro Autônomo Corporativo Open-Source](ADR-001-autonomous-corporate-engineer-architecture.md) |
| ADR-002 | [Implementação do Corp-Pipeline Master Orchestration System](ADR-002-corp-pipeline-master-orchestration-system.md) |
| ADR-003 | [Exportação de Diagramas Mermaid Dinâmicos a partir da CLI `dag` (IMP-0005)](ADR-003-dag-mermaid-export.md) |
| ADR-004 | [Motor Nativo de Mutation Testing via AST para Validação de Testes AI (IMP-0006)](ADR-004-ast-mutation-testing-engine.md) |
| ADR-005 | [Evaluation-Driven Development (EDD) & Scorecard Semântico](ADR-005-evaluation-driven-development-scorecard.md) |
| ADR-006 | [Code GraphRAG & Análise de Blast Radius / Impacto de Mudanças](ADR-006-code-graphrag-blast-radius-impact.md) |
| ADR-007 | [OpenTelemetry Agent Tracing & Span Telemetry (OTel LLMOps)](ADR-007-opentelemetry-agent-tracing.md) |
| ADR-008 | [Surgical TDD Runner Integrado ao Git Diff & Blast Radius](ADR-008-surgical-tdd-runner-git-diff.md) |
| ADR-009 | [Open-Source System-One Decision Engine (Outlines / Local SLM / ONNX NLI)](ADR-009-open-source-system-one-decisions.md) |
| ADR-010 | [Pipeline Gratuito de Fine-Tuning de SLMs para o Sistema 1 & Injeção Universal no Framework](ADR-010-free-system-one-slm-finetuning-and-injection.md) |
| ADR-011 | [MCP Enterprise Hub & Tool Multiplexer (.mcp.json Pools & System-One Pruning)](ADR-011-mcp-enterprise-hub.md) |
| ADR-012 | [AST Auto-Refactor & Self-Healing Fixer (Auto-Remediação de Código)](ADR-012-ast-auto-refactor-fixer.md) |
| ADR-013 | [System-One SLM Fine-Tuning Pipeline, Google Colab Interactive Notebook & ONNX Int8 Runtime Loader](ADR-013-system-one-slm-training-colab-onnx.md) |
| ADR-014 | [Safe Storage Optimizer & Automated Disk Hygiene System](ADR-014-disk-storage-optimization-and-cleaner.md) |
| ADR-015 | [Autonomous Benchmark & Evaluation Harness para Motores do Sistema 1](ADR-015-system-one-benchmark-eval-harness.md) |
| ADR-016 | [Multi-Agent Swarm Coordinator via MCP Enterprise Hub](ADR-016-multi-agent-swarm-coordinator-mcp.md) |
| ADR-017 | [GitHub Actions Workflow de Auto-Remediação em PRs (self-heal.yml)](ADR-017-github-actions-self-healing-ci.md) |
| ADR-018 | [Context-Aware Metaprompt Engine & Prompt Refiner (IMP-0018)](ADR-018-context-aware-metaprompt-engine.md) |
| ADR-019 | [Autonomous End-to-End Engineering Runner & Dogfooding Pipeline](ADR-019-autonomous-engineering-runner.md) |
| ADR-020 | [Gemini LoRA Modular Pipeline — Motion Graphics & Tool-Calling Dataset, Vertex SFT Formatter & AST Validator](ADR-020-gemini-lora-motion-and-tool-calling-pipeline.md) |
| ADR-021 | [Blindagem de Concorrência & Thread-Safety no Swarm e Tracer](ADR-021-concurrency-thread-safety-swarm-tracer.md) |
| ADR-022 | [Isolamento Atômico do Motor de Testes de Mutação (Safe Sandbox & Atomic Reversion)](ADR-022-atomic-mutation-testing-sandbox.md) |
| ADR-023 | [Autonomous Proactive Intelligence & Full E2E Lifecycle Hook Suite (IMP-0025)](ADR-023-autonomous-proactive-intelligence-and-full-e2e-hook-suite.md) |
| ADR-024 | [Tratamento Robusto de Timeouts Git e Eliminação de Erros Silenciosos no Pre-Flight](ADR-024-robust-git-timeouts-preflight.md) |
| ADR-025 | [Conexão Total de Módulos Desconectados, Unificação de Cache AST SHA-256 e Enriquecimento do Pipeline E2E (IMP-0026)](ADR-025-connect-disconnected-modules-and-e2e-pipeline.md) |
| ADR-026 | [Modularização e Decomposição da CLI Corporativa (IMP-0023)](ADR-026-modular-cli-architecture.md) |
| ADR-027 | [Resiliência Universal de Hooks do Ciclo de Vida e Ativação Permanente de Regras Always-On (IMP-0028)](ADR-027-always-on-orchestration-and-resilient-hooks.md) |
| ADR-028 | [Tri-Phase Adversarial Loop (Red Team 1.5 → Transcendência 1.6 → Verificação 1.7) (IMP-0026)](ADR-028-tri-phase-adversarial-dialectical-loop.md) |
| ADR-029 | [Invariante Arquitetural de Auto-Conexão e Verificação Contínua de Potência Máxima (IMP-0029)](ADR-029-continuous-capability-auto-wiring.md) |
| ADR-030 | [Resiliência de Concorrência, Sincronização & Eliminação de Erros Silenciosos (IMP-0030)](ADR-030-concurrency-resilience-and-silent-errors.md) |
| ADR-031 | [Blindagem de Qualidade, Segurança & Sandboxing de Mutação (IMP-0031)](ADR-031-imp0031-quality-security-mutation-sandboxing.md) |
| ADR-032 | [Hardening de Execução Shell no MCP Local, Unificação de Secrets LoRA & Higiene de Portfólio (Pacote P0: IMP-0034 + IMP-0035)](ADR-032-p0-security-shell-sanitization-and-repo-hygiene.md) |
| ADR-033 | [Integridade de CLI/Hooks, Correções de RAG/Benchmark/LoRA & Honestidade System-One (Onda P1: IMP-0032 + IMP-0033 + IMP-0036)](ADR-033-p1-cli-hooks-rag-cache-and-system-one-integrity.md) |
| ADR-034 | [SSE Real no Cliente MCP, Executores Plugáveis no Swarm/DAG & Auditoria AST de Wiring (Onda P2: IMP-0037 + IMP-0038 + IMP-0039)](ADR-034-p2-sse-streaming-pluggable-executors-and-ast-wiring.md) |
| ADR-035 | [Imutabilidade Estrita em DTOs Pydantic v2 & Curadoria de Skills DAILY vs LIBRARY (Onda P3: IMP-0040 + IMP-0041)](ADR-035-p3-frozen-pydantic-dtos-and-skills-curation.md) |
| ADR-036 | [Alinhamento de Runtime Antigravity, Servidor MCP Stdio Nativo & Honestidade de Execução da CLI](ADR-036-runtime-alignment-mcp-server-and-cli-honesty.md) |
| ADR-037 | [Red Team + Transcendência Automáticos no `PreInvocation`, Planejamento `MEDIUM`/`HIGH` & Ferramenta MCP `dialectic`](ADR-037-preinvocation-redteam-transcendence-and-mcp-dialectic.md) |
| ADR-038 | [Staff Tech Lead & Mentor Engine Automático Integrado ao Corp-Pipeline (`IMP-0045`)](ADR-038-staff-tech-lead-mentor-and-interview-engine.md) |
| ADR-039 | [Unificação das Fases Completas do Corp-Pipeline (Red Team 1.5, Transcendência 1.6 e Re-Verificação 1.7 no Pipeline Principal & FSM) (`IMP-0046`)](ADR-039-complete-pipeline-phases-and-fsm-dialectic.md) |
| ADR-040 | [ONNX Runtime Padrão no Sistema 1, Launcher Cross-Platform MCP e Zero Fallbacks Silenciosos](ADR-040-onnx-default-mcp-wrapper-and-observable-fallbacks.md) |
| ADR-041 | [EnvironmentDoctor, Auto-Remediacao em Escopo Seguro e Politica Resolution-First](ADR-041-environment-doctor-and-resolution-first-auto-remediation.md) |
| ADR-042 | [Sistema 1 Dual (Cross-Encoder NLI + CausalLM Token-Scoring) e Extrator de Dataset Real do Repositório](ADR-042-system-one-dual-onnx-nli-and-real-repo-dataset.md) |
| ADR-043 | [Sistema 1 Onda 2 — Arquitetura Híbrida Fast-Guard + NLI Seletivo para Triagem, Poda Semântica, Juiz Red Team e Guarda PreToolUse](ADR-043-system-one-wave2-hybrid-semantic-triage-and-guards.md) |
| ADR-044 | [Garantia de Ativação em Runtime — Auditoria de Alcançabilidade AST & Promoção de Módulos ao Loop Vivo](ADR-044-runtime-reachability-audit.md) |
| ADR-045 | [Sistema 1 Onda 3 — Roteamento Top-k de Skills, Filtro de Mutantes Equivalentes, Rubrica Semântica do Mentor & Active Learning](ADR-045-system-one-wave3-skill-routing-equivalent-mutants-active-learning.md) |
| ADR-046 | [Verificação Honesta — Red Team por Eixo Obrigatório com Evidência, Suíte em Tiers & Eval Harness Calibrado](ADR-046-honest-verification-axes-evidence-tiered-suite-eval-harness.md) |
| ADR-047 | [Wiring Vivo no Harness OpenCode — Servidor MCP Configurado & Plugin Server-Part de Ciclo de Vida](ADR-047-opencode-live-wiring-mcp-server-and-lifecycle-plugin.md) |
| ADR-048 | [Qualidade do Sistema 1 — Diagnóstico Instrumentado (AUC/Matriz/Brier), Alinhamento Treino×Avaliação & Retreino Condicionado](ADR-048-system-one-quality-diagnostics-and-gated-retraining.md) |
| ADR-049 | [Skill `o-que-voce-faria`, Subagente `frontier-staff-advisor` & Automação nos Gates 1 e 2 do Pipeline Principal](ADR-049-o-que-voce-faria-skill-and-frontier-advisor-gate-integration.md) |
| ADR-050 | [Comando Universal `/sysinit` & Wake-Up Real Multi-Harness (`IMP-0057`)](ADR-050-universal-sysinit-multi-harness-wakeup.md) |
| ADR-051 | [Verificador Anti-Teatro (`audit --reality`), Hooks Fail-Closed & Hardening Multi-Harness (`IMP-0058`)](ADR-051-anti-theater-reality-audit-and-fail-closed-hooks.md) |
| ADR-052 | [Aceleração da Suíte Pytest sem Perda de Qualidade (`IMP-0063`)](ADR-052-test-suite-acceleration-onnx-cache-and-xdist.md) |
| ADR-053 | [Fase 0 Ordenada (Refiner → Contexto → `o-que-voce-faria`) & Staff Mentor Obrigatório nos Dois Gates](ADR-053-phase0-refiner-context-oqvf-and-gate-mentor.md) |
| ADR-054 | [`PhaseContractAuditor` — Contrato Executável de Ordem de Fases & Pré-Condições de Gate](ADR-054-phase-contract-auditor.md) |
| ADR-055 | [Dialética Adversarial Real & Anti-Auto-Certificação (`IMP-0060`)](ADR-055-adversarial-anti-self-certification.md) |
| ADR-056 | [Swarm Real & MCP Hub Conectado sem Stubs (`IMP-0061`)](ADR-056-swarm-real-mcp-hub-and-stdio-transport.md) |
| ADR-057 | [Gates Fail-Closed, TDD Real e Loop de Execução Honesto (`IMP-0062`)](ADR-057-honest-gates-real-tdd-and-execution-loop.md) |
| ADR-058 | [Auto-Pipeline Enforcement — Contratos Executáveis para Fases, Gates e Registros (`IMP-0065`)](ADR-058-auto-pipeline-enforcement-contracts.md) |
| ADR-059 | [Dialética Orientada a Evidência (`IMP-0066`)](ADR-059-evidence-driven-dialectic.md) |
| ADR-060 | [Swarm Ativo nos Gates & Integração ECC (`IMP-0067`)](ADR-060-swarm-active-gates-and-ecc-integration.md) |
| ADR-061 | [Orçamento Estrutural & Decomposição de God Files (`IMP-0069`–`IMP-0073`)](ADR-061-god-file-decomposition-and-structural-budget.md) |
| ADR-062 | [Rigor Estatístico do Holdout do Sistema 1 (`IMP-0074`)](ADR-062-statistical-rigor-system-one-holdout.md) |
| ADR-063 | [Calibração e Threshold do Sistema 1 -- Decisão de Não Alterar (`IMP-0076`)](ADR-063-system-one-calibration-threshold-decision.md) |
| ADR-064 | [Executor LLM do Swarm via Servidor Local do OpenCode (`IMP-0078`)](ADR-064-swarm-llm-executor-opencode-generate.md) |
| ADR-065 | [Transporte OpenRouter Opt-in para o Executor LLM do Swarm (`IMP-0079`)](ADR-065-swarm-llm-openrouter-optin-transport.md) |
| ADR-066 | [Provedor Genérico OpenAI-Compatible (Coarena) para o Executor LLM do Swarm (`IMP-0080`)](ADR-066-generic-openai-compatible-coarena-provider.md) |
| ADR-067 | [Paridade com o Contrato de Hooks do Claude Code (`IMP-0082`)](ADR-067-claude-code-hooks-parity.md) |
| ADR-068 | [BDD/ATDD no Corp-Pipeline — Cenários Gherkin como RED Executável (`IMP-0124`)](ADR-068-bdd-atdd-corp-pipeline.md) |
| ADR-069 | [SDD Formal — Specs Versionáveis por IMP com Rastreabilidade Requisito↔Teste (`IMP-0125`)](ADR-069-sdd-formal-rastreabilidade-requisitos.md) |
| ADR-070 | [Contract-Driven Externo — Manifesto Consumer/Provider MCP + Hooks (`IMP-0126`)](ADR-070-mcp-hooks-consumer-contract.md) |
| ADR-071 | [Executor OpenCode injetavel no `cli run` (IMP-0136)](ADR-071-imp0136-opencode-executor-cli-run.md) |
| ADR-072 | [Strict audit default na CLI e timeout coerente no grafo (IMP-0139)](ADR-072-imp0139-strict-audit-default-timeout.md) |
| ADR-073 | [Strict audit no grafo bloqueia contratos/estrutura/reachability (IMP-0137)](ADR-073-imp0137-strict-audit-contracts-structure-reachability.md) |
| ADR-074 | [Phase-contract audit no run real (IMP-0138)](ADR-074-imp0138-phase-contract-runtime.md) |
| ADR-075 | [Fonte ?nica do veredito adversarial por run (IMP-0141)](ADR-075-imp0141-dedupe-dialectical-loop.md) |
| ADR-076 | [BDD/ATDD execut?vel na Fase 2 para MEDIUM/HIGH (IMP-0140)](ADR-076-imp0140-bdd-tdd-phase.md) |
| ADR-077 | [Matriz de rastreabilidade REQ <-> teste <-> cenario <-> codigo <-> PR (IMP-0152)](ADR-077-imp0152-traceability-matrix.md) |
