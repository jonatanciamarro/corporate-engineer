---
description: Executa o Corp-Pipeline completo (fases 0->6, Red Team, Gates 1/2 com frontier advisor e Staff Mentor, TDD, Pre-Flight, entrega) para uma tarefa.
---

Siga `.agents/workflows/pipeline.md` para a tarefa: `$ARGUMENTS`

Resumo do que deve acontecer:

1. Leia `state.md` e `AGENTS.md`.
2. Rode o grafo real (`AutonomousEngineeringGraph`):
   - Windows: `.venv\Scripts\python.exe -m corporate_engineer.cli run --ticket <TICKET> --task "$ARGUMENTS" --format markdown`
   - Linux/macOS: `.venv/bin/python -m corporate_engineer.cli run --ticket <TICKET> --task "$ARGUMENTS" --format markdown`
3. Use `--interactive-gates` quando o usuário quiser aprovar os Gates 1/2; `--dry-run` para simular; `--strict-audit` para bloquear em `HARDEN_REQUIRED`; `--create-pr` para abrir o PR no DELIVER e `--allow-web-auth` para permitir login pelo navegador quando não houver sessão `gh`.
4. Reporte `status`, `final_phase`, checkpoints e `audit_passed` do relatório. Nunca afirme `DELIVER` sem o relatório.
