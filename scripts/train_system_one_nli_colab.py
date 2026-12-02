# ==============================================================================
# Google Colab 1-Click Recipe: Cross-Encoder NLI Fine-Tuning (IMP-0049 / ADR-042)
# Hardware: Google Colab Free Tier (Nvidia T4 16GB) or Local CPU
# Model Target: cross-encoder/nli-deberta-v3-small
# Dataset: data/repo_splits/train_nli_pairs.jsonl
# ==============================================================================

# !pip install -q transformers datasets accelerate onnx onnxruntime optimum[onnxruntime]

import json
import shutil
from pathlib import Path

from datasets import Dataset
from optimum.onnxruntime import ORTModelForSequenceClassification, ORTQuantizer
from optimum.onnxruntime.configuration import AutoQuantizationConfig
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    Trainer,
    TrainingArguments,
)

MODEL_ID = "cross-encoder/nli-deberta-v3-small"
DATASET_PATH = "data/repo_splits/train_nli_pairs.jsonl"
OUTPUT_DIR = "models/system_one_nli"

samples = []
if Path(DATASET_PATH).exists():
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                samples.append(json.loads(line))
else:
    samples = [
        {
            "premise": "Escreva teste pytest",
            "hypothesis": "A classificação correta é: tdd-guide",
            "label": 1,
        },
        {
            "premise": "Escreva teste pytest",
            "hypothesis": "A classificação correta é: docs",
            "label": 0,
        },
    ]

tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_ID)


def _resolve_nli_label_ids(cfg):
    id2label = getattr(cfg, "id2label", None) or {}
    entail_id, contra_id = 1, 0
    for idx, name in id2label.items():
        low = str(name).lower()
        if "entail" in low:
            entail_id = int(idx)
        elif "contradict" in low:
            contra_id = int(idx)
    return entail_id, contra_id


ENTAIL_ID, CONTRA_ID = _resolve_nli_label_ids(model.config)

raw_ds = Dataset.from_list(
    [
        {
            "premise": s.get("premise", s.get("input", "")),
            "hypothesis": s.get("hypothesis", s.get("output", "")),
            "labels": ENTAIL_ID if int(s.get("label", 1)) == 1 else CONTRA_ID,
        }
        for s in samples
    ]
)


def tokenize_fn(batch):
    return tokenizer(
        batch["premise"], batch["hypothesis"], truncation=True, padding="max_length", max_length=256
    )


tokenized_ds = raw_ds.map(tokenize_fn, batched=True)
training_args = TrainingArguments(
    output_dir=OUTPUT_DIR,
    num_train_epochs=3,
    per_device_train_batch_size=16,
    learning_rate=2e-5,
    logging_steps=10,
    save_strategy="epoch",
    report_to="none",
)

trainer = Trainer(model=model, args=training_args, train_dataset=tokenized_ds, tokenizer=tokenizer)
trainer.train()
merged_dir = Path(OUTPUT_DIR) / "merged"
merged_dir.mkdir(parents=True, exist_ok=True)
trainer.save_model(str(merged_dir))
tokenizer.save_pretrained(str(merged_dir))

onnx_export_dir = Path("models/onnx_nli_export")
onnx_export_dir.mkdir(parents=True, exist_ok=True)
ort_model = ORTModelForSequenceClassification.from_pretrained(str(merged_dir), export=True)
ort_model.save_pretrained(str(onnx_export_dir))
tokenizer.save_pretrained(str(onnx_export_dir))

quantized_dir = Path("models/onnx_nli_int8")
quantized_dir.mkdir(parents=True, exist_ok=True)
quantizer = ORTQuantizer.from_pretrained(ort_model)
qconfig = AutoQuantizationConfig.avx512_vnni(is_static=False, per_channel=False)
quantizer.quantize(save_dir=str(quantized_dir), quantization_config=qconfig)

onnx_model_path = Path("models/model_int8.onnx")
onnx_model_path.parent.mkdir(parents=True, exist_ok=True)
quantized_files = list(quantized_dir.glob("*quantized*.onnx")) or list(quantized_dir.glob("*.onnx"))
if not quantized_files:
    raise FileNotFoundError(f"Nenhum artefato ONNX quantizado gerado em {quantized_dir}.")
shutil.copy2(quantized_files[0], onnx_model_path)
model.config.save_pretrained(str(onnx_model_path.parent))
tokenizer.save_pretrained(str(onnx_model_path.parent))
print(f"[✓] Modelo NLI Int8 exportado para {onnx_model_path} (pronto para ONNXNLIDecisionEngine)!")
