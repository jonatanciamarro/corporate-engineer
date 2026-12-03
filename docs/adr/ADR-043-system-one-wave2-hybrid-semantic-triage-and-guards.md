# ADR-043: Sistema 1 Onda 2 — Arquitetura Híbrida Fast-Guard + NLI Seletivo para Triagem, Poda Semântica, Juiz Red Team e Guarda PreToolUse

- **Status**: Proposed (Gate 1)
- **Data**: 2026-12-02
- **Ticket / Melhoria**: `IMP-0050` (Onda 2 do Sistema 1)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Problema

Após a Onda 1 (`IMP-0049` / `ADR-042`), o `ONNXNLIDecisionEngine` com `DebertaV2` Int8 superou a heurística no holdout (`70.0%` vs `42.5%`), porém **seis componentes críticos do pipeline** ainda dependem exclusivamente de buscas literais por substring ou regexes estáticas:

1. `SystemOneRouter.triage_failure()` e `prune_context()` (`system_one/router.py`) não consultam `self.engine`.
2. `MCPEnterpriseHub.prune_tools_for_prompt()` (`mcp/hub.py`) promete usar o Sistema 1 na docstring, mas usa apenas interseção léxica de palavras.
3. `ContextAwarePromptRefiner.detect_domain()` (`prompt/refiner.py`) retorna `"general"` quando nenhuma keyword literal bate, e `ProactiveAnticipator` (`orchestrator/anticipator.py`) usa `_MEDIUM_RISK_KEYWORDS` estática.
4. `AdversarialRedTeam` (`orchestrator/adversarial.py`) depende de regexes e padrões manuais de negação, gerando risco de falsos positivos em especificações que já descrevem mitigações.
5. `evaluate_tool_security()` (`quality/tool_security_guard.py`) inspeciona apenas padrões de segredos (`CanonicalSecretScanner`), sem avaliar comandos destrutivos ou exfiltração.
6. `SystemOneDatasetGenerator` e `RepoDatasetExtractor` ainda não geram pares de treino para essas novas frentes (`failure_triage`, `red_team_judge`, `tool_safety`, `context_pruning`) nem mesclam diffs com segredos simulados para calibrar `assess_risk`.

Por outro lado, como uma chamada NLI CPU (`DebertaV2` Int8) leva `~160 ms` (ou `~1.0–1.4 s` em multi-choice), rodar NLI incondicionalmente em todos os hooks adicionaria latência excessiva no hot-path e quebraria testes determinísticos se não houver isolamentos.

---

## 2. Requisitos Não-Funcionais & SLAs

- **Orçamento de Latência (Híbrido Fast-Guard + NLI Seletivo)**:
  - Caminhos inequívocos (secrets, `rm -rf /`, timeouts explícitos, domínios com match forte) resolvem em **`< 2 ms`** via Fast-Guard determinístico sem acionar o modelo neural.
  - O Sistema 1 ONNX é acionado **seletivamente** apenas em ambiguidades reais (score léxico `0`, tracebacks sem keyword óbvia, risco ambíguo ou julgamento de falso positivo).
- **Invariante de Segurança (`Zero-Trust`)**: O `CanonicalSecretScanner` e o Fast-Guard de comandos destrutivos NUNCA podem ser flexibilizados ou sobrescritos por decisão probabilística do Sistema 1.
- **Imutabilidade & Concorrência**: Modelos em `models.py` permanecem `_FrozenDTO`; acesso a estado compartilhado em `MCPEnterpriseHub` continua protegido por `threading.RLock()`.
- **Retrocompatibilidade de Contratos e Testes**: Construtores e funções existentes preservam defaults seguros para que testes unitários sem modelo ONNX (ou com `HeuristicDecisionEngine`) continuem determinísticos.

---

## 3. Decisão Arquitetural

Adotar o padrão **Híbrido Fast-Guard + NLI Seletivo (`IMP-0050`)**:

1. **Roteador Semântico Completo (`system_one/router.py`, `models.py`)**:
   - Estender `FailureActionDecision` e `ContextPruningReport` com `engine_name` e `fallback_reason`.
   - `triage_failure()`: Fast-Guard para falhas óbvias + `self.engine.decide_choice` em tracebacks ambíguos.
   - `prune_context()`: Fast-Guard léxico + re-ranqueamento semântico via `self.engine` quando não há interseção léxica ou quando `semantic_rerank=True`.
   - Novos métodos: `judge_red_team_finding()` (entailment de vulnerabilidade não mitigada vs mitigada) e `classify_tool_safety()` (risco destrutivo/exfiltração em chamadas de ferramenta).
2. **Poda Semântica no Hub MCP (`mcp/hub.py`)**:
   - `MCPEnterpriseHub` recebe `router` opcional (injetável) e aciona ranking semântico em `prune_tools_for_prompt()` quando o score léxico é insuficiente ou `use_semantic_rerank=True`.
3. **Acoplamento Seletivo no `Refiner`, `Anticipator`, `RedTeam` e `PreToolUse`**:
   - `ContextAwarePromptRefiner`: aciona `self.router` quando `detect_domain()` cair em `"general"`.
   - `ProactiveAnticipator`: injeta `self.router` no `refiner` e usa `assess_risk()` seletivo para prompts ambíguos fora de bypass.
   - `AdversarialRedTeam`: suporte a `router` + `enable_semantic_judge` para filtrar falsos positivos quando há sinal contextual de mitigação sem suprimir vulnerabilidades reais.
   - `evaluate_tool_security()`: Fast-Guard determinístico para segredos (`CanonicalSecretScanner`) + padrões de comandos destrutivos/exfiltração (`_DANGEROUS_COMMAND_PATTERNS`) + camada semântica seletiva via `router.classify_tool_safety()`.
4. **Expansão de Dataset & CLI (`dataset.py`, `repo_extractor.py`, `cli/commands/system_one.py`)**:
   - Novos geradores e pares NLI para `failure_triage`, `red_team_judge`, `tool_safety`, `context_pruning` e diffs híbridos de risco (`RISK_TEMPLATES` + repo commits).
   - Novos modos na CLI `decide --mode`: `failure`, `tool-safety`, `red-team-judge`, `prune-context`.

---

## 4. Consequências & Riscos

- **Positivas**: Elimina pontos cegos léxicos no roteamento, poda de tools/AST, triagem de erros, Red Team e `PreToolUse`, mantendo `< 2 ms` no caminho rápido e preparando dados prontos para o retreino Onda 2.
- **Riscos & Mitigações**:
  - *Falso negativo de segurança por erro do SLM*: mitigado mantendo `CanonicalSecretScanner` e `_DANGEROUS_COMMAND_PATTERNS` como bloqueio hard incondicional antes da camada neural.
  - *Explosão de latência em `PreInvocation`*: mitigado acionando NLI seletivamente apenas quando o Fast-Guard não tem certeza.
