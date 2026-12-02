# ADR-042: Sistema 1 Dual (Cross-Encoder NLI + CausalLM Token-Scoring) e Extrator de Dataset Real do Repositório

- **Status**: Accepted / Implemented
- **Data**: 2026-12-01
- **Ticket / Melhoria**: `IMP-0049` (Onda 1; com registro de roadmap `IMP-0050` Onda 2 e `IMP-0051` Onda 3)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Problema

Após a `IMP-0048` (`ADR-041`), `onnxruntime` passou a carregar nativamente no Windows Sandbox via `msvc-runtime` + `register_windows_dll_directories()`, e `ONNXNLIDecisionEngine` ganhou proteção explícita contra pontuação indevida de cabeças `CausalLM` (`len(logits) > 1000`). Contudo, dois bloqueios impedem o treinamento e a inferência real do Sistema 1:

1. **Desalinhamento Trainer ↔ Inferência ONNX**:
   - `SystemOneTrainer` gera exclusivamente receita SFT/LoRA para `Qwen/Qwen2.5-0.5B-Instruct` (`CausalLM`, `vocab_size=151936`, presente em `models/model.onnx` e `models/config.json`).
   - `ONNXNLIDecisionEngine._score_pair()` exige uma cabeça `SequenceClassification` / NLI (`<= 16` logits) e rejeita cabeças `CausalLM` com fallback para heurística.
2. **Dataset Sintético Limitado e Sem Split Anti-Vazamento**:
   - `SystemOneDatasetGenerator` possui apenas ~46 templates estáticos repetidos, sem extração de dados reais do repositório (`git log`, ADRs, `improvement-backlog.md`), sem sanitização garantida de segredos em diffs reais e sem particionamento agrupado (`train`/`val`/`test`) contra *data leakage*.

---

## 2. Requisitos Não-Funcionais & SLAs

- **Latência de Inferência CPU (`ONNX Int8`)**: P95 `< 25 ms` para Cross-Encoder NLI compacto em prompts curtos (`<= 256` tokens).
- **Segurança & Zero-Secret**: Todo diff/commit/texto extraído do histórico Git deve ser escaneado e mascarado/filtrado via `CanonicalSecretScanner` antes de ser persistido em `data/*.jsonl`.
- **Segurança em Subprocessos & Concorrência**: Comandos `git` no extrator devem usar `shell=False`, lista de argumentos explícita, `timeout=15.0s`, tratamento de `_is_dubious_ownership_error` (usando `-c safe.directory=*` somente quando estritamente necessário ou falhando de forma observável) e validação canônica de caminhos confinados ao workspace.
- **Imutabilidade & Retrocompatibilidade**: Contratos em `models.py` devem herdar `_FrozenDTO`; `ONNXNLIDecisionEngine` mantém `allow_causal_lm_scoring=False` por padrão para preservar a invariante do `ADR-041`.

---

## 3. Decisão Arquitetural

Adotar a **Arquitetura Dual para o Sistema 1 (`IMP-0049`)**:

1. **Cross-Encoder NLI Compacto como Padrão no `SystemOneTrainer` (`training_mode="nli"`)**:
   - Suportar `training_mode` (`"nli"` padrão recomendado com encoder compacto `cross-encoder/nli-deberta-v3-small`, e `"causal_lm"` opcional para `Qwen/Qwen2.5-0.5B-Instruct`).
   - No modo `"nli"`, gerar pares `(premise, hypothesis, label)` compatíveis com `ORTModelForSequenceClassification` + quantização Int8 (`models/model_int8.onnx`) e leitura automática de `id2label` de `config.json` no `ONNXNLIDecisionEngine` para mapear corretamente o logit de `entailment`.
2. **Scoring Calibrado de Tokens-Alvo para `CausalLM` no `ONNXNLIDecisionEngine`**:
   - Adicionar suporte opcional `allow_causal_lm_scoring: bool = False` (com `RLock` thread-safe).
   - Quando `False` (padrão), mantém o bloqueio estrito do `ADR-041` (`FallbackEvent` para heurística).
   - Quando `True`, resolve os `token_id`s dos candidatos (ex.: `"True"`/`"False"` ou rótulos de escolha) via tokenizer e aplica `softmax` exclusivamente sobre os logits dos tokens candidatos, evitando pontuação espúria do vocabulário inteiro.
3. **Extrator de Dataset Real do Repositório (`RepoDatasetExtractor`)**:
   - Extrair exemplos reais de: (a) commits convencionais e estatísticas de diff (`git log`), (b) ADRs em `docs/adr/ADR-*.md` e (c) itens do `.agents/orchestration/improvement-backlog.md`.
   - Sanitizar todo conteúdo via `CanonicalSecretScanner` (descartando ou mascarando amostras com achados), deduplicar por hash SHA-256 e aplicar split determinístico agrupado por `source_group` (`train`/`val`/`test`) para evitar vazamento entre treino e benchmark.
4. **Auto-Wiring Completo (5 Elos) & Roadmap em Ondas**:
   - Contratos `_FrozenDTO` em `models.py`, exportação em `system_one/__init__.py` e `__init__.py`, subcomandos/flags CLI em `dataset` (`extract-repo`, `--training-mode`, `--source`) e `decide` (`--allow-causal-lm`), mapeamento em `ContextAwarePromptRefiner` e auditoria AST `CapabilityWiringAuditor`.
   - Registrar **Onda 2 (`IMP-0050`)** e **Onda 3 (`IMP-0051`)** no `improvement-backlog.md` com status `SAVED_NOT_APPROVED`.

---

## 4. Consequências & Riscos

- **Positivas**: Fecha o ciclo real `Extração Real -> Treino NLI/CausalLM -> Exportação ONNX Int8 -> Inferência Real -> Benchmark sem Leakage`.
- **Riscos & Mitigações**:
  - *Vazamento de segredo em histórico Git*: mitigado com filtro obrigatório pelo `CanonicalSecretScanner` antes da escrita em disco.
  - *Travamento de subprocesso Git / Path Traversal*: mitigado com `timeout=15.0s`, `shell=False` e confinamento estrito do `output_path` ao workspace.
  - *Mapeamento incorreto de rótulos NLI (`CONTRADICTION`/`ENTAILMENT`/`NEUTRAL`)*: mitigado lendo `id2label` do `config.json` adjacente ao `.onnx` com fallback seguro.
