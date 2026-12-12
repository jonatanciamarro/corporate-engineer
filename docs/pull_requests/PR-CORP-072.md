# PR-CORP-072 -- refactor(models): IMP-0072 -- Pacote `models/` por domínio com re-export integral (ADR-061)

> **Branch**: `feat/IMP-0072-models-package`
> **Base**: `main` (`722d8f6`, pós-merge `PR #87`)
> **ADR**: `docs/adr/ADR-061-god-file-decomposition-and-structural-budget.md`
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED (audit --strict PASS | 785 tests collected | Ruff 0 [325 files formatted] | Mypy 0 [175] | Secrets 0 | audit --wiring --strict PASS | reachability 64 modules 0 orphans)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0072` |
| Categoria | `ARCHITECTURE` / `MAINTAINABILITY` |
| Título | Decomposição do `models.py` em pacote `models/` por domínio (re-export retrocompatível) |
| ADR | `ADR-061` |
| Branch | `feat/IMP-0072-models-package` |
| Risco | `HIGH` (módulo de maior fan-in do repositório: 48 importadores) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`audit --strict`) | PASS | `785` testes coletados, execução completa PASS |
| Ruff check / format | PASS | `All checks passed!` / `325 files already formatted` |
| Mypy | PASS | `0 issues` em `175` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | strict PASS; `64` módulos, `0` órfãos, `0` CLI-only |

## 3. Resumo das Mudanças

1. **`models.py` → `models/` (10 domínios)**: `base` (20), `adversarial` (239), `orchestration` (459),
   `quality` (303), `system_one` (187), `mcp` (94), `eval` (150), `lora` (67), `telemetry` (62),
   `rag` (35) — maior submódulo **459 LOC** (limite 800).
2. **Re-export integral (`models/__init__.py`)**: todos os 121 DTOs + a constante
   `DEFAULT_ACTIVE_LEARNING_FLOOR` continuam importáveis por
   `from corporate_engineer.models import X`, com identidade de objeto preservada
   (sem definições duplicadas).
3. **Grafo de dependências acíclico**: dependências entre domínios calculadas por AST **incluindo
   forward refs em string** (ex.: `list["ChaosTestCase"]`); DTOs do doctor co-localizados em
   `quality` e `TaskInput` em `orchestration` para eliminar o ciclo `quality ↔ orchestration`.
4. **Reachability estrita**: consumidores vivos (server MCP, router, scorecard, impact, tracer)
   passaram a importar dos submódulos definidores; `models.lora` (consumido apenas pelo
   ferramental LoRA offline) foi declarado no allowlist `OFFLINE_TOOL` com justificativa.
5. **Docs vivas**: `AGENTS.md` e `GEMINI.md` atualizados para o novo mapa de arquitetura.

## 4. TDD & Evidências

- `tests/test_models_package_decomposition.py` (4 testes RED→GREEN): superfície pública congelada
  por golden (122 nomes, `__module__`-aware), pacote com os 10 domínios, identidade de re-export e
  teto de 800 LOC por submódulo.
- Red Team (`dialectic`): `VERIFIED` com execução da Chaos Matrix.

## 5. Riscos & Rollback

- **Riscos**: ciclo de import entre submódulos ou perda de símbolo no re-export — mitigados pelo
  golden da superfície e pela checagem de DAG do gerador; wiring/reachability estritos no
  Pre-Flight.
- **Rollback**: `git revert` do PR restaura `models.py` monolítico; nenhum importador externo
  precisa mudar (o pacote é a única superfície).

## 6. Checklist

- [x] Golden de superfície pública preservado
- [x] TDD RED→GREEN
- [x] Pre-Flight completo (`audit --strict`)
- [x] `audit --wiring --strict` + reachability
- [x] `state.md` e backlog atualizados
