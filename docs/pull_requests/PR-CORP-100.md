# PR-CORP-100 -- feat(sprint7): IMP-0108/0110/0113 -- Qualidade & CI

> **Branch**: `feat/IMP-0108-sprint7-quality-ci`
> **Base**: `main` (`32db4fa`, merge do [PR #132](https://github.com/jonatanciamarro/corporate-engineer/pull/132))
> **Ref**: `IMP-0108`, `IMP-0110`, `IMP-0113` (Sprint 7)
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0108` + `IMP-0110` + `IMP-0113` |
| Categoria | `QUALITY` / `RELIABILITY` |
| Sprint | 7 de 8 |
| Risco | `LOW` (config de cobertura, workflow e resolução de workers) |

## 2. Problema / Limitação Atual

1. Piso de cobertura 85 com baseline 87 -- 2 pp de folga para regressão silenciosa.
2. O mutation noturno não guardava histórico: score era efêmero.
3. `--workers auto` usava todos os CPUs mesmo em máquina de 8 GB, derrubando o processo.

## 3. Mudanças

1. **`pyproject.toml` + `RUNBOOK`** (`IMP-0108`): `fail_under = 87` (ratchet: só sobe) e regra documentada.
2. **`mutation-nightly.yml`** (`IMP-0110`): cache rolante `mutation-trend.jsonl` (`cache/restore` +
   `cache/save`), comparação com o score anterior e `::warning::` quando cai > 5 pp.
3. **`quality/gate.py`** (`IMP-0113`): `_total_ram_gb` (ctypes no Windows / sysconf no POSIX) e
   `_resolve_worker_count`, que capa `auto` a 4 workers com aviso em stderr quando RAM < 12 GB.

## 4. TDD (RED → GREEN)

`tests/test_sprint7_quality_ci.py` (novo, 3 testes):
- piso >= 87 e regra de ratchet no RUNBOOK;
- workflow noturno com restore/save do trend e warning;
- resolução de workers: `auto`→`4` com 8 GB, `8` explícito intacto, `None` intacto, `auto` com 32 GB intacto.

Resultado: **6 passed** (inclui os 3 do `test_sprint3_ci_coverage.py`); YAML do workflow validado.

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest tests/test_sprint7_quality_ci.py tests/test_sprint3_ci_coverage.py` | **6 passed** |
| `ruff check` (arquivos alterados) | **0 erros** |
| YAML do `mutation-nightly.yml` | **OK** |
| Pre-push strict audit | executado no push desta branch |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: configuração de cobertura, workflow noturno e resolução de workers do audit.
- **Rollback**: revert do PR; o piso volta a 85.
- **Riscos**: piso 87 exige testes em todo código novo (intencional); a leitura de RAM é best-effort
  e degrada para `auto`.

## 7. Checklist

- [x] Itens aprovados pelo usuário
- [x] TDD RED -> GREEN (3 testes)
- [x] backlog + state.md + este documento
- [ ] Pre-Flight final (pre-push no push da branch)
