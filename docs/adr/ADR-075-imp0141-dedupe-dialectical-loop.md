# ADR-075: Fonte ?nica do veredito adversarial por run (IMP-0141)

- **Status**: Aceito (Gate 1 confirmado)
- **Data**: 2026-12-30
- **Relacionado**: IMP-0141

## Contexto
Em MEDIUM/HIGH, `run_dialectical_loop` rodava 2x por run: na Fase 0 (`ProactiveAnticipator._run_dialectical_stress_test`) e de novo em `run_planning_dialectic_phase` para as Fases 1.5-1.7. Vereditos podiam divergir e o custo era dobrado.

## Decisao
- `AnticipationPlan` ganha `dialectical_result` opcional (fonte ?nica).
- Fase 0 popula o campo no mesmo loop que j? alimentava oqvf/mentor/hook.
- `run_planning_dialectic_phase` reutiliza `anticipation_plan.dialectical_result` quando presente; sem ele (LOW/custom), roda o `AdversarialLoopCoordinator` uma ?nica vez como fallback (fast-path bypass em LOW).
- Assinatura de `anticipate_with_spec` e contrato do hook `proactive_advisor` preservados.

## Consequencias
- Metade das execu??es do loop adversarial em MEDIUM/HIGH; mesmo veredito em Fase 0, 1.5-1.7, Gate 1 e `details`.
