# PR-CORP-073 -- refactor(adversarial): IMP-0073 -- Split adversarial.py by stage with re-export facade (ADR-061)

> **Branch**: `feat/IMP-0073-adversarial-stage-split`
> **Base**: `main` (`582316d`, pós-merge `PR #89`)
> **ADR**: `docs/adr/ADR-061-god-file-decomposition-and-structural-budget.md`
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED (audit --strict PASS | 788 tests collected | Ruff 0 [330 files formatted] | Mypy 0 [179] | Secrets 0 | audit --wiring --strict PASS | reachability 67 modules 0 orphans)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0073` (metade `adversarial.py`) |
| Categoria | `MAINTAINABILITY` / `ARCHITECTURE` |
| Título | Decomposição do `adversarial.py` por estágio com fachada de re-export |
| ADR | `ADR-061` |
| Branch | `feat/IMP-0073-adversarial-stage-split` |
| Risco | `HIGH` (motor dialético central do pipeline) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`audit --strict`) | PASS | `788` testes coletados, execução completa PASS |
| Ruff check / format | PASS | `All checks passed!` / `330 files already formatted` |
| Mypy | PASS | `0 issues` em `179` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | strict PASS; `67` módulos, `0` órfãos, `0` CLI-only |

## 3. Resumo das Mudanças

1. **`adversarial_rules.py` (640 LOC)**: regras e heurísticas de plano (padrões de ameaça,
   severidade, AST do plano, evidência por digest), `_ReVerifyContext`, `_ASTFinding` e
   `ProbeRunner`.
2. **`adversarial_red_team.py` (568 LOC)**: `AdversarialRedTeam` (ataque, hardening e
   re-verificação por eixo).
3. **`adversarial_coordination.py` (559 LOC)**: `AdversarialLoopCoordinator`,
   `ArchitectureTranscender`, `collect_git_evidence` e `ChaosMatrixExecutor`.
4. **`adversarial.py` (56 LOC)**: fachada que preserva a superfície histórica de imports
   (classes, funções e nomes privados) via `__all__` explícito.
5. **Baseline estrutural**: entrada de `AdversarialRedTeam.attack` renomeada para o novo
   caminho (mesma violação realocada, nunca ampliada) e podada depois; ofensor
   `_analyze_plan_ast` congelado no `per-file-ignores` do ratchet ruff.

## 4. TDD & Evidências

- `tests/test_adversarial_decomposition.py` (3 testes RED→GREEN): superfície do módulo
  congelada por golden, os 3 módulos de estágio existem e ficam ≤ 800 LOC, identidade dos
  re-exports preservada.
- `107` testes adversariais verdes (dialética, evidência, anti-autocertificação, IMP-0031,
  verificação honesta, triagem semântica, runtime/wiring).
- Red Team (`dialectic`): `VERIFIED` com execução da Chaos Matrix.

## 5. Riscos & Rollback

- **Riscos**: quebra de imports internos (mitigado pela fachada) e perda de decoradores no
  move (detectada pelo teste `_ReVerifyContext` e corrigida).
- **Rollback**: `git revert` do PR restaura o `adversarial.py` monolítico; a fachada garante
  que nenhum importador precise mudar.

## 6. Checklist

- [x] Superfície pública (e privada) congelada por golden
- [x] TDD RED→GREEN
- [x] Pre-Flight completo (`audit --strict`)
- [x] `audit --wiring --strict` + reachability
- [x] `state.md` e backlog atualizados
