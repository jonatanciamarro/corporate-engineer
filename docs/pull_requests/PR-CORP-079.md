# PR-CORP-079 -- chore(models): Revisão read-only dos artefatos ONNX do Sistema 1

> **Branch**: `docs/S1-onnx-artifact-review`
> **Base**: `main` (`19cd413`, pós-merge `PR #101`)
> **Ref**: `ADR-041`, `ADR-042`, `ADR-062 §6` (item `S1-ARTIFACT`)
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED (audit --strict PASS | 808 tests collected | Ruff 0 | Mypy 0 [185] | Secrets 0 | audit --wiring --strict PASS)`

## 1. Motivação

Fechar a última pendência explícita do Sistema 1: revisar o artefato `models/model_int8.onnx` (e vizinhos) sem alterar pesos, threshold ou semântica viva.

## 2. Evidência medida (2026-12-12)

| Check | Resultado |
|---|---|
| `model_int8.onnx` (172 MB) | `inputs=input_ids,attention_mask`; `outputs=logits[batch,3]`; producer `onnx.quantize`; custom `onnx.infer=onnxruntime.quant` |
| `config.json` | `DebertaV2ForSequenceClassification`, `id2label={0:contradiction,1:entailment,2:neutral}` -- **consistente** com a saída de 3 classes |
| `tokenizer.json` (8.6 MB) | SHA-256 `3ce4ce37b95420bf...` -- idêntico ao empacotado no zip; vocábulo compatível (inferência funciona) |
| Acurácia Int8 no v2 | **90.24%** (37/41), ECE `0.076` |
| Candidato de carga | `models/model_int8.onnx` é o **primeiro** de `_DEFAULT_MODEL_CANDIDATES` |
| `model.onnx` (632 MB) | **NÃO é NLI**: Qwen2 CausalLM (24 camadas, KV cache, `logits[...,151936]`); rejeitado pelo guard `_CausalLMVocabError` em **41/41** casos (comportamento do ADR-041 correto) |
| `generation_config.json` | Resíduo do Qwen2 (`bos_token_id=151643`, `temperature/top_p`) -- **inconsistente** com o NLI DeBERTa |
| `system_one_nli_onnx_v2.zip` (121 MB) | `model_int8.onnx` e `tokenizer.json` **idênticos** aos vivos; `config.json` interno **diferente** (`d0253e71...` vs `68511fed...`) -- não confiável como backup |

## 3. Veredito

- **`model_int8.onnx`: SAUDÁVEL -- manter.** É o artefato NLI real, consistente com `config.json`/tokenizer e com `90.24%` de acurácia no v2.
- **`model.onnx`: inútil para o NLI.** O engine o rejeita corretamente, mas ele é o 2º candidato da lista: se o Int8 faltar, todo run cai no fallback. Pesa 632 MB.
- **`generation_config.json`: resíduo enganoso** (Qwen2) ao lado do NLI.
- **Zip: redundante** e com config divergente.

## 4. Proposta de limpeza (`IMP-0077`, exige aprovação)

1. Remover `models/model.onnx` de `_DEFAULT_MODEL_CANDIDATES` (nunca pode servir o NLI).
2. Apagar localmente `models/model.onnx`, `models/generation_config.json` e `models/system_one_nli_onnx_v2.zip` (artefatos git-ignored; sem perda de capacidade medida).
3. Revalidar `doctor`/`eval-holdout` após a remoção.

## 5. Riscos & Rollback

- **Riscos**: nenhum para a inferência atual (o Int8 é o primeiro candidato); a remoção do candidato CausalLM só elimina caminhos garantidamente rejeitados.
- **Rollback**: os artefatos podem ser restaurados do zip/backup externo; o código volta por `git revert`.

## 6. Checklist

- [x] Revisão read-only (nenhum peso/threshold alterado)
- [x] Evidência de grafo, consistência e acurácia registradas
- [x] Proposta de limpeza registrada no backlog
- [x] Pre-Flight completo (`audit --strict`)
