# ANÁLISE — Guia E2E de Engenharia Corporativa × Realidade do Trabalho

> **Tipo**: análise documental (read-only no código; nenhum módulo de `src/` alterado)
> **Data**: 2026-12-15
> **Entrada**: *Guia Definitivo: Engenharia de Software Corporativa E2E* (PDF fornecido pelo usuário; 6 fases + glossário + script de entrevista)
> **Pergunta**: este guia descreve o trabalho real em empresa? E como o `corporate-engineer` se posiciona em relação a ele?

---

## 1. Contexto & Veredito Curto

O guia é um bom mapa do **caminho feliz** de uma empresa de produto bem organizada: demanda de negócio → ticket com critérios de aceite → branch isolada → planejamento → implementação → testes locais → PR → CI → code review → merge → CD → produção com observabilidade.

O projeto `corporate-engineer` foi construído sobre esse modelo de mundo. O veredito desta análise:

- **Como vocabulário e sequência: excelente.** Ensina o júnior a se perguntar as coisas certas.
- **Como descrição do dia a dia de um júnior: otimista.** Falta o lado humano e operacional (§5), e faltam fricções que o próprio repo viveu de verdade (§4).
- **Mapeamento com o projeto**: o guia cobre o ciclo de vida de um *serviço*; o projeto cobre a metade de *engenharia de código* desse ciclo (fases 1–4), com rigor maior que o guia, e fica de fora das fases 5–6 por desenho (§3).

---

## 2. As 6 Fases do Guia, Resumidas

| Fase | O que o guia descreve | Núcleo real |
|---|---|---|
| 1. Origem da demanda | Diretoria → PM/Tech Lead → ticket (Jira/Linear) com user story, critérios de aceite e DoD; sprint planning | A demanda vem do negócio, não do desenvolvedor |
| 2. Cockpit IA-nativo | Branch isolada, arquitetura com IA (`/plan`, `/grill-me`), contratos Pydantic, implementação modular com regras, testes locais | Você transforma o ticket em especificação executável |
| 3. CI | Commit semântico, push, PR, GitHub Actions (linters, security scanners, suíte inteira) | O robô da nuvem é o primeiro juiz |
| 4. Code review | Tech Lead revisa o **diff**, não o projeto todo; aprova e faz merge | Humano aprova; máquina não se auto-aprova |
| 5. CD & deploy | Docker build → registry → deploy orquestrado → zero-downtime com health check | O merge dispara a entrega |
| 6. Produção & observabilidade | Logs estruturados, painéis (Grafana/Datadog/CloudWatch), Sentry no Slack, hotfix com teste | Produção alimenta o desenvolvimento de volta |

---

## 3. Mapeamento Guia × `corporate-engineer`

| Fase do guia | O que o projeto já tem | Onde |
|---|---|---|
| 1. Demanda & ticket | A demanda entra no loop Corp-Pipeline; escopo é fechado por entrevista (`grill-me_v2`) e plano (`plan_v2`); backlog versionado | `.agents/skills/`, `.agents/orchestration/improvement-backlog.md` |
| 1. DoD & aceite | Definition of Done = Gates 1/2 fail-closed + Pre-Flight obrigatório | `AGENTS.md`, `orchestrator/graph.py` |
| 2. Branch isolada | Disciplina de branch travada por contrato executável | `quality/contract_enforcer.py` (`branch-discipline`) |
| 2. Contratos Pydantic | `_FrozenDTO` (Pydantic v2, `frozen=True`) como padrão de DTO | `src/corporate_engineer/models/` |
| 2. Implementação modular | Regras + hooks vivos (guard de segredos, auto-healer AST, advisor proativo) | `.agents/hooks.json`, `.opencode/plugins/`, `.claude/settings.json` |
| 2. Testes locais | Suíte em tiers (smoke/slow), Hypothesis, holdout do Sistema 1 com rigor estatístico (CI95, McNemar) | `tests/`, `eval/holdout.py` |
| 3. Commit semântico | Contrato `conventional-commit` + hook `commit-msg` | `quality/contract_enforcer.py`, git hooks |
| 3. PR & CI | PR documentado por ticket (`PR-CORP-*.md`), GitHub Actions, audit estrito | `docs/pull_requests/`, `.github/workflows/ci.yml` |
| 3. Security scanners | `CanonicalSecretScanner` + `secret_scanner.py` no pre-flight e no hook `Stop` | `quality/`, `.agents/skills/corp-pipeline/scripts/` |
| 4. Code review & aprovação | **Gate 2** com parecer do `frontier-staff-advisor` e brief do `staff-mentor`; o agente nunca se auto-aprova | `orchestrator/graph.py`, `orchestrator/staff_mentor.py` |
| 5. CD & deploy | **Fora de escopo por desenho** — o projeto termina na entrega do PR; não há Docker/K8s/deploy de serviço | — |
| 6. Produção & observabilidade | **Fora de escopo para o serviço**, mas existe análogo *do próprio agente*: tracing OTel, telemetria de fallback, `doctor`, `/sysinit`, eval harness | `telemetry/`, `quality/doctor.py`, `orchestrator/sysinit.py`, `eval/` |

**Leitura**: o projeto é mais rigoroso que o guia nas fases 1–4 (contratos executáveis, gates fail-closed, auditoria de wiring/reachability, dialética adversarial com evidência) e simplesmente não faz as fases 5–6, que pertencem ao ciclo de vida de um serviço em produção, não ao de um framework de engenharia.

---

## 4. O Que o Guia Simplifica (com Evidência Deste Repo)

1. **Ambiente que quebra.** O guia assume `pytest` funcionando. Em 2026-12-15, nesta sessão, a base do Python do `uv` sumiu, a `.venv` ficou órfã e os hooks fail-closed bloquearam `shell`/`write`/`edit` até a reinstalação. Em empresa: máquina nova, VPN, proxy, credenciais expiradas, toolchain divergente.
2. **"Funciona na minha máquina".** O repo tem histórico real de um golden test não-hermético ao artefato ONNX local (presente em dev, ausente no CI) que deixou o CI vermelho por semanas até ser corrigido no `IMP-0083`. O guia não menciona diferença dev × CI.
3. **Flaky tests.** Já ocorreram hang de `asyncio.run` no sandbox e `WinError 1314` de privilégio de symlink no Windows. O guia trata "100% passed" como sinal binário.
4. **Ticket mal definido.** Nesta mesma sessão, o refiner classificou uma tarefa puramente documental no domínio `quality` com módulos de `src/` como alvo — heurística erra. Em empresa, ticket ambíguo é a regra, não a exceção: critério de aceite incompleto, dependência de outro time, escopo mudando no meio.
5. **Review é processo social.** O guia mostra um Tech Lead aprovando. Na prática: múltiplos revisores, idas e voltas, estilo subjetivo, PR grande demais, prazo pressionando merge.
6. **Produção não é dashboard.** Sentry apitando é o começo de um incidente, não o fim: on-call, mitigação, rollback, migração de dados, LGPD/compliance e postmortem ficam de fora do guia.
7. **"pytest -v → 100% Passed" é gate fraco sozinho.** Passar em teste ≠ estar correto — o próprio projeto mede isso: o Sistema 1 só foi declarado estatisticamente suportado com CI95, McNemar e holdout selado (`ADR-062`), não com "os testes passaram".
8. **O "script de ouro" da entrevista é decorável.** Entrevistador bom fura o discurso: "conta um teste de borda real", "já quebrou produção? o que fez?", "como você decidiu o trade-off?".

---

## 5. Proposta de Seção 7 para o Guia — O Lado Humano & Operacional

> Texto pronto para ser anexado ao guia como "7. O que a esteira não mostra".

### 7.1. Ambiente que quebra (o primeiro dia não é código)
Antes do primeiro ticket: clone, setup, PATH, virtualenv, permissões de admin, VPN, proxy e credenciais. Espere horas de setup, não minutos. Aprenda a diagnosticar ambiente antes de culpar o código.

### 7.2. Ticket ruim (a regra, não a exceção)
Histórias vagas, critérios de aceite incompletos, dependências de outro time, escopo que muda no meio da sprint. A habilidade júnior mais valiosa é **perguntar cedo**: o que exatamente é "pronto"? Quem consome este payload? Qual o comportamento em erro?

### 7.3. Review político e social
O diff é revisado por humanos com opiniões. Espere comentários de estilo, sugestões de refatoração e rodadas. Aprenda a: responder tecnicamente sem defensividade, aceitar o que é convenção do time, argumentar com evidência quando discordar, e manter o PR pequeno e fácil de revisar.

### 7.4. On-call e incidente
Um dia o alerta apita. Ordem correta: **mitigar primeiro, entender depois**. Rollback, desligar feature, avisar o time. Postmortem sem culpa vem depois. Todo hotfix precisa de teste de regressão antes de entrar.

### 7.5. Legado e dívida técnica
A maior parte do codebase não foi escrita por você, com padrões que já mudaram, testes frágeis e CI lento. Aprender a ler e mudar código legado com segurança (testes de caracterização antes de refatorar) vale mais que saber o framework da moda.

---

## 6. Como Usar Este Guia (recomendação)

- **Júnior**: use como checklist de vocabulário e de perguntas certas (aceite, DoD, diff, health check). Ele te dá a *moldura*; o §5 te dá a *vida real*.
- **Entrevista**: use o script de ouro como estrutura, mas substitua frases genéricas por **uma história concreta** com número (ex.: "reduzi a latência de X para Y; descobri um golden test não-hermético que mascarava A/B").
- **Com o `corporate-engineer`**: o repo serve como laboratório de prática das fases 1–4 com disciplina forçada (TDD, gates, contratos, pre-flight). As fases 5–6 precisam de outro ambiente (deploy real ou simulado) para serem treinadas.

---

## 7. Verificação Deste Documento

- **Docs-only**: nenhum teste, Ruff ou Mypy aplicável (arquivo markdown; sem código de produção alterado).
- **Secret scan** executado sobre o arquivo antes da entrega.
- **Fontes**: guia E2E do usuário (PDF); `state.md`; ADRs do repo; sessão de 2026-12-15 (reativação do ambiente e refiner).
