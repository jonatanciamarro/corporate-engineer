# ADR-041: EnvironmentDoctor, Auto-Remediacao em Escopo Seguro e Politica Resolution-First

- **Status**: Accepted / Implemented
- **Data**: 2026-12-01
- **Ticket / Melhoria**: `IMP-0048`
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Problema

Após a `IMP-0047` (`ADR-040`), o framework passou a registrar fallbacks estruturados via `FallbackEvent` em `stderr`, mas dois problemas práticos permaneciam na experiência real de uso (especialmente no Windows Sandbox sem VC++ Redistributable global):

1. **Observabilidade passiva sem auto-remediação**: Quando `import onnxruntime` falhava por ausência de `msvcp140.dll` / `vcruntime140*.dll`, o sistema apenas registrava o fallback para heurística e aguardava ação manual do usuário.
2. **Assinatura real de `models/model.onnx` (`Qwen2ForCausalLM`)**: Ao destravar o `onnxruntime` via `msvc-runtime` dentro da `.venv` + `os.add_dll_directory()`, o modelo `models/model.onnx` exige `position_ids` + `past_key_values.{0..23}.{key,value}` e emite `151.936` logits de vocabulário CausalLM (não uma cabeça de classificação NLI calibrada). Sem validação explícita, um CausalLM base seria pontuado como se fosse um classificador NLI.

---

## 2. Requisitos Não-Funcionais & SLAs

- **Loop Fechado (`Probe -> Safe-Scope Remediate -> Re-Verify -> Circuit Breaker`)**: Todo diagnóstico deve testar a capacidade real, tentar auto-reparo **somente** no escopo `SAFE_LOCAL` (ex.: registrar diretórios DLL e instalar `msvc-runtime` na `.venv`), **re-verificar** após o reparo e cachear o resultado para evitar latência ou *retry storms* no hot path.
- **Fronteira Estrita de Segurança (`SAFE_LOCAL` vs `SYSTEM_MUTATION`)**: Nunca alterar `C:\Windows\System32`, registro do sistema ou arquivos fora da `.venv`/workspace sem aprovação humana explícita.
- **Transparência CausalLM vs NLI**: `ONNXNLIDecisionEngine` deve preencher `position_ids` / `past_key_values.*` corretamente e degradar com `FallbackEvent` explícito quando detectar cabeça CausalLM de vocabulário (`> 1000` logits) não calibrada para NLI.

---

## 3. Decisão Arquitetural

1. **Contratos & Motor `EnvironmentDoctor` (`models.py`, `quality/doctor.py`, `telemetry/fallback.py`)**:
   - Introduzir `RemediationScope`, `DoctorCheckStatus`, `DoctorCheckResult`, `EnvironmentDoctorReport` (`_FrozenDTO`) e `AnticipationPlan.doctor_summary`.
   - `register_windows_dll_directories()` (idempotente sob `RLock`) registra `sys.prefix`, `sys.prefix/Scripts`, `sys.prefix/Library/bin` e `sys.base_prefix` no carregador de DLLs do Windows.
   - `EnvironmentDoctor.run(fix=..., use_cache=...)` verifica `.venv`, `onnxruntime` (auto-instalando `msvc-runtime` na `.venv` quando `fix=True`), artefatos `models/`, `launch_mcp.mjs` e prioridade `.venv` em `.agents/hooks.json`.
   - Declarar `msvc-runtime>=14.40; sys_platform == 'win32'` no extra `[onnx]` em `pyproject.toml`.
2. **Acoplamento E2E (`nli_engine.py`, `anticipator.py`, `hooks_runner.py`, `cli`, `mcp/server.py`, `.agents/rules/`)**:
   - `ONNXNLIDecisionEngine` chama `register_windows_dll_directories()`, suporta tensores `position_ids` / `past_key_values.*` e rejeita cabeças CausalLM não calibradas com fallback explícito.
   - CLI `corporate-engineer doctor [--fix] [--no-cache]`, ferramenta MCP read-only `env_doctor` (`mutating=False`), `ProactiveAnticipator.doctor_summary`, tag `ENV:...` em `PreInvocation` e diretriz `Resolution-First` em `corp-pipeline-orchestrator.md`.

---

## 4. Consequências & Riscos

- **Positivas**: `onnxruntime 1.32.0` carrega nativamente no Windows Sandbox sem privilégios de administrador; pendências `SAFE_LOCAL` são detectadas, auto-reparadas e re-verificadas automaticamente.
- **Mitigações**: Cache em processo impede re-execução de probes no hot path; `pip_installer` tem timeout de 60s e `env_doctor` via MCP permanece estritamente `mutating=False`.
