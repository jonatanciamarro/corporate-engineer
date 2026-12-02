# ==============================================================================
# Google Colab 1-Click Recipe: Cross-Encoder NLI Fine-Tuning (IMP-0049 / ADR-042)
# Hardware: Google Colab Free Tier (Nvidia T4 16GB) or Local CPU
# Model Target: cross-encoder/nli-deberta-v3-small
# Dataset: data/repo_splits/train_nli_pairs.jsonl
# ==============================================================================

# !pip install -q "huggingface-hub>=0.25.0,<1.0" "transformers>=4.44.0,<5.0" "diffusers==0.31.0" datasets accelerate onnx onnxruntime "optimum[onnxruntime]"

import inspect
import json
import shutil
from pathlib import Path

import torch
from datasets import Dataset
from onnxruntime.quantization import QuantType, quantize_dynamic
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
            "hypothesis": "tdd-guide: Shift-left TDD e pytest",
            "label": 1,
        },
        {"premise": "Escreva teste pytest", "hypothesis": "docs: Documentação", "label": 0},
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
    num_train_epochs=5,
    per_device_train_batch_size=16,
    learning_rate=3e-5,
    warmup_ratio=0.1,
    logging_steps=10,
    save_strategy="epoch",
    report_to="none",
)

trainer_params = inspect.signature(Trainer.__init__).parameters
tok_kwarg = (
    {"processing_class": tokenizer}
    if "processing_class" in trainer_params
    else {"tokenizer": tokenizer}
)
trainer = Trainer(model=model, args=training_args, train_dataset=tokenized_ds, **tok_kwarg)
trainer.train()
merged_dir = Path(OUTPUT_DIR) / "merged"
merged_dir.mkdir(parents=True, exist_ok=True)
trainer.save_model(str(merged_dir))
tokenizer.save_pretrained(str(merged_dir))

onnx_model_path = Path("models/model_int8.onnx")
onnx_model_path.parent.mkdir(parents=True, exist_ok=True)
exported_via_optimum = False

try:
    from optimum.onnxruntime import ORTModelForSequenceClassification, ORTQuantizer
    from optimum.onnxruntime.configuration import AutoQuantizationConfig

    onnx_export_dir = Path("models/onnx_nli_export")
    onnx_export_dir.mkdir(parents=True, exist_ok=True)
    ort_model = ORTModelForSequenceClassification.from_pretrained(str(merged_dir), export=True)
    ort_model.save_pretrained(str(onnx_export_dir))

    quantized_dir = Path("models/onnx_nli_int8")
    quantized_dir.mkdir(parents=True, exist_ok=True)
    quantizer = ORTQuantizer.from_pretrained(ort_model)
    qconfig = AutoQuantizationConfig.avx512_vnni(is_static=False, per_channel=False)
    quantizer.quantize(save_dir=str(quantized_dir), quantization_config=qconfig)
    quantized_files = list(quantized_dir.glob("*quantized*.onnx")) or list(
        quantized_dir.glob("*.onnx")
    )
    if quantized_files:
        shutil.copy2(quantized_files[0], onnx_model_path)
        exported_via_optimum = True
except (ImportError, RuntimeError, ValueError, OSError, AttributeError) as exc:
    print(
        f"[!] Optimum ONNX export indisponível ({exc}); usando torch.onnx.export + quantize_dynamic..."
    )

if not exported_via_optimum:
    cpu_model = AutoModelForSequenceClassification.from_pretrained(str(merged_dir)).to("cpu").eval()
    dummy = tokenizer("premise", "hypothesis", return_tensors="pt", truncation=True, max_length=256)
    fp32_path = Path("models/onnx_nli_export/model_fp32.onnx")
    fp32_path.parent.mkdir(parents=True, exist_ok=True)
    input_names = [k for k in ("input_ids", "attention_mask", "token_type_ids") if k in dummy]
    dynamic_axes = {name: {0: "batch_size", 1: "sequence_length"} for name in input_names}
    dynamic_axes["logits"] = {0: "batch_size"}
    torch.onnx.export(
        cpu_model,
        tuple(dummy[k] for k in input_names),
        str(fp32_path),
        input_names=input_names,
        output_names=["logits"],
        dynamic_axes=dynamic_axes,
        opset_version=17,
    )
    quantize_dynamic(str(fp32_path), str(onnx_model_path), weight_type=QuantType.QInt8)

model.config.save_pretrained(str(onnx_model_path.parent))
tokenizer.save_pretrained(str(onnx_model_path.parent))
print(f"[✓] Modelo NLI Int8 exportado para {onnx_model_path} (pronto para ONNXNLIDecisionEngine)!")
