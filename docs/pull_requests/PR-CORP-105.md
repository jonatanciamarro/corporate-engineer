# PR-CORP-105 -- fix(eval): AST self-healing preserva comentários

> **Branch**: `fix/ast-healer-preserve-comments`
> **Base**: `main` (`73aaadb`)
> **Ref**: `IMP-0012` (fixer) + `IMP-0025` (auto-healer) -- bugfix de comportamento observado
> **Status**: `VERIFIED` (merged [PR #136](https://github.com/jonatanciamarro/corporate-engineer/pull/136))
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0012` + `IMP-0025` |
| Categoria | `QUALITY` / `MAINTAINABILITY` |
| Risco | `LOW` (mesmas transformações; apenas a forma de aplicação muda) |

## 2. Problema / Limitação Atual

O `ASTSelfHealingFixer` serializava o módulo inteiro com `ast.unparse(tree)` após qualquer
correção. Isso descartava silenciosamente comentários, shebang, encoding e a formatação de todo
o código não tocado -- inclusive diretivas `noqa` e `type: ignore` -- a cada edição processada
pelo hook `post_tool_auto_healer` (PostToolUse).

## 3. Mudanças

1. **`src/corporate_engineer/eval/fixer.py`**: as três transformações (`init_return_none`,
   `mutable_default_argument`, `redundant_pass`) agora emitem edições cirúrgicas de texto
   (`_TextEdit`) sobre o fonte original, aplicadas de trás para frente (`_apply_edits`); colunas
   UTF-8 do AST são convertidas para offsets de caractere; o preâmbulo defensivo é inserido em
   linha própria após a docstring; o resultado é validado com `ast.parse`.
2. **`tests/test_fixer.py`**: teste de regressão garantindo que shebang, comentários de módulo,
   comentários inline e `noqa` sobrevivem ao healing.

## 4. TDD (RED → GREEN)

`tests/test_fixer.py` (9 testes):

- RED confirmado: o novo teste falhava no comportamento antigo (shebang/comentários removidos).
- GREEN: **9 passed**.

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest tests/test_fixer.py` | **9 passed** |
| `ruff check` (2 arquivos) | **0 erros** |
| Secret scan (pre-commit) | **PASS** |
| Contract audit (pre-commit) | **PASS** |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: `ASTSelfHealingFixer` (CLI `fix` + hook `post_tool_auto_healer`). As
  transformações são as mesmas; muda apenas como são materializadas no arquivo.
- **Rollback**: revert do PR.
- **Riscos**: posições do AST em arquivos com não-ASCII exigem a conversão byte→char (coberta);
  a inserção de preâmbulo é pulada quando não há linha disponível, preservando a semântica.

## 7. Checklist

- [x] Itens aprovados pelo usuário
- [x] TDD RED -> GREEN (1 teste novo + 8 existentes)
- [ ] backlog + state.md (fora do escopo deste PR)
- [ ] Pre-Flight final (pre-push no push da branch)
