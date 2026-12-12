# PR-CORP-078 -- feat(mentor): IMP-0068 -- Conteúdo contextual do Staff Mentor + higiene UTF-8

> **Branch**: `feat/IMP-0068-contextual-mentor-content`
> **Base**: `main` (`3f33afb`, pós-merge `PR #99`)
> **ADR**: `ADR-038` (Staff Mentor), item `IMP-0068`
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED (audit --strict PASS | 807 tests collected | Ruff 0 [342 files formatted] | Mypy 0 [184] | Secrets 0 | audit --wiring --strict PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0068` |
| Categoria | `CAPABILITY` / `QUALITY` |
| Título | Conteúdo contextual do Staff Mentor (analogia/dicas/quiz derivados do AST, template só como fallback rotulado) |
| ADR | `ADR-038` |
| Branch | `feat/IMP-0068-contextual-mentor-content` |
| Risco | `MEDIUM` (motor pedagógico usado nos Gates) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`audit --strict`) | PASS | `807` testes coletados, execução completa PASS |
| Ruff check / format | PASS | `All checks passed!` / `342 files already formatted` |
| Mypy | PASS | `0 issues` em `184` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | strict PASS |

## 3. Resumo das Mudanças

1. **`_TargetFacts` + `_scan_target_facts` (`staff_mentor.py`)**: mede os arquivos-alvo
   confinados -- classes, funções de topo, maior função (LOC), classe mais larga (nº de
   métodos) e blocos de exceção ampla.
2. **Derivação contextual**: `_derive_analogy` ancora a metáfora do perfil nos números
   medidos; `_derive_tips` gera dicas a partir dos achados (função longa, `except` amplo,
   god class, mapa do alvo); `_derive_quiz` ancora a pergunta no símbolo mais concentrado.
3. **`StaffBriefReport.context_source` (aditivo, default `template`)**: rotula `ast` quando o
   conteúdo foi derivado dos arquivos e `template` no fallback explícito (sem alvo em disco).
4. **Higiene UTF-8 (item 15)**: `pr_automator.py` e `stack_detector.py` ganharam
   `_configure_utf8_streams()` -- todos os scripts standalone do corp-pipeline agora
   sobrevivem a consoles cp1252.

## 4. TDD & Evidências

- `tests/test_mentor_contextual_content.py` (4 testes RED→GREEN): derivação AST (função
  grande, exceção ampla, classe larga e nomes reais no texto), fallback rotulado sem alvos,
  caminho `QUICK_TIP` contextual e `LOW` sem alvos permanecendo template.
- Regressão: `22 passed` nos três arquivos de mentor; `stack_detector.py` executado com o
  repo real após o hardening.
- Red Team (`dialectic`): `VERIFIED`.

## 5. Riscos & Rollback

- **Riscos**: conteúdo derivado de arquivos não confinados -- mitigado por
  `_resolve_confined_file` (path confinement) e teste dedicado.
- **Rollback**: `git revert` do PR; o campo `context_source` é aditivo e o fallback
  mantém o comportamento anterior quando não há alvo.

## 6. Checklist

- [x] TDD RED→GREEN
- [x] Pre-Flight completo (`audit --strict`)
- [x] `audit --wiring --strict`
- [x] `state.md` e backlog atualizados
