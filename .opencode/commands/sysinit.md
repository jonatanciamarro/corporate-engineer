---
description: Acorda o Corp-Pipeline no OpenCode executando probes reais (Git/state.md, EnvironmentDoctor, ONNX NLI, handshake MCP, secret/wiring gate).
---

Execute o protocolo universal de inicialização em `.agents/workflows/sysinit.md`:

1. Leia `state.md` na raiz do repositório.
2. Execute a tool MCP `sysinit_probe` (read-only) **e/ou** rode via terminal:
   - Windows: `.venv\Scripts\python.exe -m corporate_engineer.cli sysinit --format markdown`
   - Linux/macOS: `.venv/bin/python -m corporate_engineer.cli sysinit --format markdown`
3. Compare as ferramentas MCP visíveis no catálogo do OpenCode com `expected_mcp_tools_count`; se `sysinit_probe` ainda não aparecer no catálogo da sessão, avise explicitamente **`MCP_CACHE_STALE`** (reconectar MCP no OpenCode).
4. Apresente o status real (`READY` | `REMEDIATED` | `DEGRADED`), eventuais fallbacks/pendências e o próximo passo do `state.md`.
