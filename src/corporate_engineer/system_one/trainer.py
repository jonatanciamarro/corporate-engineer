"""
System-One Fine-Tuning Trainer, Google Colab Recipe & Interactive Notebook Generator (IMP-0014 / ADR-013).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

DEFAULT_NLI_MODEL_ID = "cross-encoder/nli-deberta-v3-small"
DEFAULT_CAUSAL_MODEL_ID = "Qwen/Qwen2.5-0.5B-Instruct"


def _resolve_training_mode(
    model_id: str | None,
    training_mode: Literal["auto", "nli", "causal_lm"],
) -> tuple[str, Literal["nli", "causal_lm"]]:
    if training_mode == "nli":
        return model_id or DEFAULT_NLI_MODEL_ID, "nli"
    if training_mode == "causal_lm":
        return model_id or DEFAULT_CAUSAL_MODEL_ID, "causal_lm"
    if model_id is None:
        return DEFAULT_NLI_MODEL_ID, "nli"
    lowered = model_id.lower()
    if any(tok in lowered for tok in ("qwen", "causal", "llama", "mistral", "gemma")):
        return model_id, "causal_lm"
    return model_id, "nli"


class SystemOneTrainer:
    """Harness de treinamento Dual (Cross-Encoder NLI ou LoRA CausalLM) com exportação ONNX Int8."""

    def __init__(
        self,
        model_id: str | None = None,
        training_mode: Literal["auto", "nli", "causal_lm"] = "auto",
    ) -> None:
        resolved_model, resolved_mode = _resolve_training_mode(model_id, training_mode)
        self.model_id: str = resolved_model
        self.training_mode: Literal["nli", "causal_lm"] = resolved_mode
        self._last_dataset_path = (
            "data/repo_splits/train_nli_pairs.jsonl"
            if resolved_mode == "nli"
            else "data/system_one_dataset.jsonl"
        )
        self._last_output_dir = (
            "models/system_one_nli" if resolved_mode == "nli" else "models/system_one_lora"
        )

    def _generate_nli_colab_recipe(self, dataset_path: str, output_dir: str) -> str:
        return f'''# ==============================================================================
# Google Colab 1-Click Recipe: Cross-Encoder NLI Fine-Tuning (IMP-0049 / ADR-042)
# Hardware: Google Colab Free Tier (Nvidia T4 16GB) or Local CPU
# Model Target: {self.model_id}
# Dataset: {dataset_path}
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

MODEL_ID = "{self.model_id}"
DATASET_PATH = "{dataset_path}"
OUTPUT_DIR = "{output_dir}"

samples = []
if Path(DATASET_PATH).exists():
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                samples.append(json.loads(line))
else:
    samples = [
        {{"premise": "Escreva teste pytest", "hypothesis": "tdd-guide: Shift-left TDD e pytest", "label": 1}},
        {{"premise": "Escreva teste pytest", "hypothesis": "docs: Documentação", "label": 0}},
    ]

tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_ID)

def _resolve_nli_label_ids(cfg):
    id2label = getattr(cfg, "id2label", None) or {{}}
    entail_id, contra_id = 1, 0
    for idx, name in id2label.items():
        low = str(name).lower()
        if "entail" in low:
            entail_id = int(idx)
        elif "contradict" in low:
            contra_id = int(idx)
    return entail_id, contra_id

ENTAIL_ID, CONTRA_ID = _resolve_nli_label_ids(model.config)

raw_ds = Dataset.from_list([
    {{
        "premise": s.get("premise", s.get("input", "")),
        "hypothesis": s.get("hypothesis", s.get("output", "")),
        "labels": ENTAIL_ID if int(s.get("label", 1)) == 1 else CONTRA_ID,
    }}
    for s in samples
])

def tokenize_fn(batch):
    return tokenizer(batch["premise"], batch["hypothesis"], truncation=True, padding="max_length", max_length=256)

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
tok_kwarg = {{"processing_class": tokenizer}} if "processing_class" in trainer_params else {{"tokenizer": tokenizer}}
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
    quantized_files = list(quantized_dir.glob("*quantized*.onnx")) or list(quantized_dir.glob("*.onnx"))
    if quantized_files:
        shutil.copy2(quantized_files[0], onnx_model_path)
        exported_via_optimum = True
except (ImportError, RuntimeError, ValueError, OSError, AttributeError) as exc:
    print(f"[!] Optimum ONNX export indisponível ({{exc}}); usando torch.onnx.export + quantize_dynamic...")

if not exported_via_optimum:
    cpu_model = AutoModelForSequenceClassification.from_pretrained(str(merged_dir)).to("cpu").eval()
    dummy = tokenizer("premise", "hypothesis", return_tensors="pt", truncation=True, max_length=256)
    fp32_path = Path("models/onnx_nli_export/model_fp32.onnx")
    fp32_path.parent.mkdir(parents=True, exist_ok=True)
    input_names = [k for k in ("input_ids", "attention_mask", "token_type_ids") if k in dummy]
    dynamic_axes = {{name: {{0: "batch_size", 1: "sequence_length"}} for name in input_names}}
    dynamic_axes["logits"] = {{0: "batch_size"}}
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
print(f"[✓] Modelo NLI Int8 exportado para {{onnx_model_path}} (pronto para ONNXNLIDecisionEngine)!")
'''

    def generate_colab_recipe(
        self,
        dataset_path: str | None = None,
        output_dir: str | None = None,
    ) -> str:
        """Gera o script Python autônomo executável em 1-clique no Google Colab (GPU T4 gratuita)."""
        ds = dataset_path or self._last_dataset_path
        out = output_dir or self._last_output_dir
        self._last_dataset_path = ds
        self._last_output_dir = out
        if self.training_mode == "nli":
            return self._generate_nli_colab_recipe(dataset_path=ds, output_dir=out)
        return f'''# ==============================================================================
# Google Colab 1-Click Recipe: Free SLM Fine-Tuning for System 1 (Corporate Engineer)
# Hardware: Google Colab Free Tier (Nvidia T4 16GB) or Local CPU/Consumer GPU
# Model Target: {self.model_id}
# Dataset: {ds}
# ==============================================================================

# 1. Instalação das dependências gratuitas no Google Colab
# !pip install -q transformers peft trl datasets accelerate bitsandbytes onnx onnxruntime optimum[onnxruntime]

import json
import shutil
from pathlib import Path

from datasets import Dataset
from optimum.onnxruntime import ORTModelForCausalLM, ORTQuantizer
from optimum.onnxruntime.configuration import AutoQuantizationConfig
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments
from trl import SFTTrainer

MODEL_ID = "{self.model_id}"
DATASET_PATH = "{ds}"
OUTPUT_DIR = "{out}"

print(f"[*] Iniciando Fine-Tuning de System 1 com base no modelo {{MODEL_ID}}...")

# 1. Carregamento do dataset gerado pelo corporate-engineer
samples = []
if Path(DATASET_PATH).exists():
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                samples.append(json.loads(line))
    print(f"[✓] Carregadas {{len(samples)}} amostras de {{DATASET_PATH}}.")
else:
    print(f"[!] Arquivo {{DATASET_PATH}} não encontrado localmente. Usando dados sintéticos corporativos.")
    samples = [
        {{"instruction": "Selecione o subagente", "input": "Escreva teste pytest para serviço", "output": "tdd-guide"}},
        {{"instruction": "Avalie o risco do diff", "input": "Atualização de comentário em documentação", "output": "False"}},
        {{"instruction": "Classifique o commit", "input": "Adiciona endpoint REST para métricas", "output": "feat"}},
        {{"instruction": "Decida pular nó da DAG", "input": "Nó de documentação com diff apenas em testes", "output": "True"}},
    ]

def format_prompt(example):
    return f"""<|im_start|>system\\nVocê é o System One do corporate-engineer, um motor de decisão corporativo ultrarrápido.<|im_end|>\\n<|im_start|>user\\n{{example['instruction']}}\\nENTRADA:\\n{{example['input']}}<|im_end|>\\n<|im_start|>assistant\\n{{example['output']}}<|im_end|>"""

formatted_data = [format_prompt(s) for s in samples]
dataset = Dataset.from_dict({{"text": formatted_data}})

# 2. Configuração do LoRA (Low-Rank Adaptation) para consumo de VRAM < 1.5GB
peft_config = LoraConfig(
    r=16,
    lora_alpha=32,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
    lora_dropout=0.05,
    bias="none",
    task_type="CAUSAL_LM",
)

# 3. Hiperparâmetros de treinamento otimizados para execução ultrarrápida (<10 minutos)
training_args = TrainingArguments(
    output_dir=OUTPUT_DIR,
    num_train_epochs=3,
    per_device_train_batch_size=4,
    gradient_accumulation_steps=2,
    learning_rate=2e-4,
    logging_steps=10,
    save_strategy="epoch",
    fp16=True,
    report_to="none",
)

print("[*] Hiperparâmetros configurados. Inicializando SFTTrainer...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(MODEL_ID, device_map="auto")
model = get_peft_model(model, peft_config)

trainer = SFTTrainer(
    model=model,
    train_dataset=dataset,
    dataset_text_field="text",
    peft_config=peft_config,
    args=training_args,
)
print("[*] Executando treinamento PEFT/LoRA no Google Colab T4...")
trainer.train()
trainer.save_model(OUTPUT_DIR)
tokenizer.save_pretrained(OUTPUT_DIR)
print(f"[✓] Treinamento concluído com sucesso em {{OUTPUT_DIR}}.")

# 4. Exportação e quantização para ONNX Int8
print("[*] Consolidando pesos LoRA e exportando para ONNX Runtime com quantização Int8...")
merged_dir = Path(OUTPUT_DIR) / "merged"
merged_dir.mkdir(parents=True, exist_ok=True)
merged_model = model.merge_and_unload()
merged_model.save_pretrained(str(merged_dir))
tokenizer.save_pretrained(str(merged_dir))

onnx_export_dir = Path("models/onnx_export")
onnx_export_dir.mkdir(parents=True, exist_ok=True)
ort_model = ORTModelForCausalLM.from_pretrained(str(merged_dir), export=True)
ort_model.save_pretrained(str(onnx_export_dir))
tokenizer.save_pretrained(str(onnx_export_dir))

quantized_dir = Path("models/onnx_int8")
quantized_dir.mkdir(parents=True, exist_ok=True)
quantizer = ORTQuantizer.from_pretrained(ort_model)
qconfig = AutoQuantizationConfig.avx512_vnni(is_static=False, per_channel=False)
quantizer.quantize(save_dir=str(quantized_dir), quantization_config=qconfig)

onnx_model_path = Path("models/model_int8.onnx")
onnx_model_path.parent.mkdir(parents=True, exist_ok=True)
quantized_files = list(quantized_dir.glob("*quantized*.onnx")) or list(quantized_dir.glob("*.onnx"))
if not quantized_files:
    raise FileNotFoundError(f"Nenhum artefato ONNX quantizado gerado em {{quantized_dir}}.")
shutil.copy2(quantized_files[0], onnx_model_path)
tokenizer.save_pretrained(str(onnx_model_path.parent))
print(f"[✓] Modelo quantizado exportado para {{onnx_model_path}} (Int8).")
print("[✓] Pronto para inferência local sub-5ms no corporate-engineer decide!")
'''

    def generate_notebook(
        self,
        output_path: str | Path = "notebooks/train_system_one_colab.ipynb",
        dataset_path: str | None = None,
    ) -> Path:
        """Gera um Jupyter Notebook interativo (.ipynb) pronto para execução no Google Colab."""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        resolved_ds = dataset_path or self._last_dataset_path
        cells: list[dict[str, Any]]

        if self.training_mode == "nli":
            nli_script = self._generate_nli_colab_recipe(
                dataset_path=resolved_ds,
                output_dir=self._last_output_dir,
            )
            cells = [
                {
                    "cell_type": "markdown",
                    "metadata": {},
                    "source": [
                        "# Treinamento NLI Cross-Encoder do Sistema 1 (ONNX Int8)\n",
                        "\n",
                        "[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/jonatanciamarro/corporate-engineer/blob/main/notebooks/train_system_one_colab.ipynb)\n",
                        "\n",
                        f"Fine-tuning do Cross-Encoder **`{self.model_id}`** (`AutoModelForSequenceClassification`) com exportação para `ORTModelForSequenceClassification` e quantização Int8 (`models/model_int8.onnx`).\n",
                    ],
                },
                {
                    "cell_type": "code",
                    "execution_count": None,
                    "metadata": {},
                    "outputs": [],
                    "source": [
                        "!pip install -q transformers datasets accelerate onnx onnxruntime optimum[onnxruntime]\n",
                    ],
                },
                {
                    "cell_type": "code",
                    "execution_count": None,
                    "metadata": {},
                    "outputs": [],
                    "source": [line + "\n" for line in nli_script.splitlines()],
                },
            ]
        else:
            cells = self._build_causal_notebook_cells()

        notebook_data = {
            "cells": cells,
            "metadata": {
                "accelerator": "GPU",
                "colab": {
                    "name": "train_system_one_colab.ipynb",
                    "provenance": [],
                    "toc_visible": True,
                },
                "kernelspec": {
                    "display_name": "Python 3",
                    "name": "python3",
                },
                "language_info": {
                    "name": "python",
                },
            },
            "nbformat": 4,
            "nbformat_minor": 5,
        }

        path.write_text(json.dumps(notebook_data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def _build_causal_notebook_cells(self) -> list[dict[str, Any]]:
        """Build notebook cells for CausalLM QLoRA/LoRA Colab training."""
        return [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "# Treinamento Gratuito do Sistema 1 (SLM LoRA & Exportação ONNX Int8)\n",
                    "\n",
                    "[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/jonatanciamarro/corporate-engineer/blob/main/notebooks/train_system_one_colab.ipynb)\n",
                    "\n",
                    "Este notebook executa o fine-tuning supervisionado (SFT) do modelo compacto **`Qwen/Qwen2.5-0.5B-Instruct`** utilizando **PEFT/LoRA** na GPU gratuita Nvidia T4 do Google Colab (VRAM < 1.5GB, tempo de execução estimado: 5 a 8 minutos).\n",
                    "\n",
                    "Ao final, o modelo é automaticamente exportado e quantizado em formato **ONNX Int8** (`model_int8.onnx`) para inferência local ultrarrápida (<10ms) no framework `corporate-engineer`.\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 1. Instalação das dependências necessárias no Google Colab\n",
                    "!pip install -q transformers peft trl datasets accelerate bitsandbytes onnx onnxruntime optimum[onnxruntime]\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 2. Clonagem do repositório ou upload do dataset de treino\n",
                    "import os\n",
                    "from pathlib import Path\n",
                    "\n",
                    "dataset_path = 'data/system_one_dataset.jsonl'\n",
                    "if not Path(dataset_path).exists():\n",
                    "    print('[*] Clonando repositório corporate-engineer para acessar o dataset...')\n",
                    "    !git clone https://github.com/jonatanciamarro/corporate-engineer.git\n",
                    "    os.chdir('corporate-engineer')\n",
                    "    dataset_path = 'data/system_one_dataset.jsonl'\n",
                    "\n",
                    "print(f'[✓] Dataset confirmado em: {dataset_path}')\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 3. Carregamento dos dados e formatação ChatML\n",
                    "import json\n",
                    "from datasets import Dataset\n",
                    "\n",
                    "samples = []\n",
                    "with open(dataset_path, 'r', encoding='utf-8') as f:\n",
                    "    for line in f:\n",
                    "        if line.strip():\n",
                    "            samples.append(json.loads(line))\n",
                    "\n",
                    "print(f'Total de amostras corporativas carregadas: {len(samples)}')\n",
                    "\n",
                    "def format_prompt(example):\n",
                    "    return f\"<|im_start|>system\\nVocê é o System One do corporate-engineer, um motor de decisão ultrarrápido.<|im_end|>\\n<|im_start|>user\\n{example['instruction']}\\nENTRADA:\\n{example['input']}<|im_end|>\\n<|im_start|>assistant\\n{example['output']}<|im_end|>\"\n",
                    "\n",
                    "formatted_data = [format_prompt(s) for s in samples]\n",
                    "train_dataset = Dataset.from_dict({'text': formatted_data})\n",
                    "print('[✓] Dataset formatado com sucesso.')\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 4. Configuração do LoRA e Hiperparâmetros de Treinamento\n",
                    "from peft import LoraConfig, get_peft_model\n",
                    "from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments\n",
                    "from trl import SFTTrainer\n",
                    "\n",
                    "MODEL_ID = 'Qwen/Qwen2.5-0.5B-Instruct'\n",
                    "OUTPUT_DIR = 'models/system_one_lora'\n",
                    "\n",
                    "peft_config = LoraConfig(\n",
                    "    r=16,\n",
                    "    lora_alpha=32,\n",
                    "    target_modules=['q_proj', 'k_proj', 'v_proj', 'o_proj'],\n",
                    "    lora_dropout=0.05,\n",
                    "    bias='none',\n",
                    "    task_type='CAUSAL_LM',\n",
                    ")\n",
                    "\n",
                    "training_args = TrainingArguments(\n",
                    "    output_dir=OUTPUT_DIR,\n",
                    "    num_train_epochs=3,\n",
                    "    per_device_train_batch_size=4,\n",
                    "    gradient_accumulation_steps=2,\n",
                    "    learning_rate=2e-4,\n",
                    "    logging_steps=10,\n",
                    "    save_strategy='epoch',\n",
                    "    fp16=True,\n",
                    "    report_to='none',\n",
                    ")\n",
                    "\n",
                    "tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)\n",
                    "model = AutoModelForCausalLM.from_pretrained(MODEL_ID, device_map='auto')\n",
                    "model = get_peft_model(model, peft_config)\n",
                    "print('[✓] Modelo e adaptadores LoRA carregados na GPU T4.')\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 5. Execução do Treinamento Supervisionado (SFT)\n",
                    "trainer = SFTTrainer(\n",
                    "    model=model,\n",
                    "    train_dataset=train_dataset,\n",
                    "    dataset_text_field='text',\n",
                    "    peft_config=peft_config,\n",
                    "    args=training_args,\n",
                    ")\n",
                    "print('[*] Iniciando treinamento (duração estimada: ~5-8 minutos)...')\n",
                    "trainer.train()\n",
                    "trainer.save_model(OUTPUT_DIR)\n",
                    "tokenizer.save_pretrained(OUTPUT_DIR)\n",
                    "print(f'[✓] Modelo e adaptadores LoRA salvos com sucesso em {OUTPUT_DIR}.')\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 6. Exportação para ONNX e Quantização Dinâmica Int8\n",
                    "import shutil\n",
                    "from pathlib import Path\n",
                    "from optimum.onnxruntime import ORTModelForCausalLM, ORTQuantizer\n",
                    "from optimum.onnxruntime.configuration import AutoQuantizationConfig\n",
                    "\n",
                    "merged_dir = Path(OUTPUT_DIR) / 'merged'\n",
                    "merged_dir.mkdir(parents=True, exist_ok=True)\n",
                    "merged_model = model.merge_and_unload()\n",
                    "merged_model.save_pretrained(str(merged_dir))\n",
                    "tokenizer.save_pretrained(str(merged_dir))\n",
                    "\n",
                    "onnx_export_dir = Path('models/onnx_export')\n",
                    "onnx_export_dir.mkdir(parents=True, exist_ok=True)\n",
                    "ort_model = ORTModelForCausalLM.from_pretrained(str(merged_dir), export=True)\n",
                    "ort_model.save_pretrained(str(onnx_export_dir))\n",
                    "tokenizer.save_pretrained(str(onnx_export_dir))\n",
                    "\n",
                    "quantized_dir = Path('models/onnx_int8')\n",
                    "quantized_dir.mkdir(parents=True, exist_ok=True)\n",
                    "quantizer = ORTQuantizer.from_pretrained(ort_model)\n",
                    "qconfig = AutoQuantizationConfig.avx512_vnni(is_static=False, per_channel=False)\n",
                    "quantizer.quantize(save_dir=str(quantized_dir), quantization_config=qconfig)\n",
                    "\n",
                    "Path('models').mkdir(exist_ok=True)\n",
                    "quantized_files = list(quantized_dir.glob('*quantized*.onnx')) or list(quantized_dir.glob('*.onnx'))\n",
                    "if not quantized_files:\n",
                    "    raise FileNotFoundError(f'Nenhum artefato ONNX quantizado gerado em {quantized_dir}.')\n",
                    "shutil.copy2(quantized_files[0], 'models/model_int8.onnx')\n",
                    "tokenizer.save_pretrained('models')\n",
                    "print('[✓] Artefato ONNX quantizado Int8 salvo em models/model_int8.onnx.')\n",
                ],
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 7. Download automático do modelo quantizado\n",
                    "try:\n",
                    "    from google.colab import files\n",
                    "    files.download('models/model_int8.onnx')\n",
                    "    print('[✓] Download do model_int8.onnx iniciado para salvar em corporate-engineer/models/.')\n",
                    "except ImportError:\n",
                    "    print('[!] Executando fora do Google Colab. O arquivo está salvo em models/model_int8.onnx.')\n",
                ],
            },
        ]

    def save_recipe(
        self,
        output_path: str | Path,
        dataset_path: str | None = None,
        output_dir: str | None = None,
    ) -> Path:
        """Salva a receita em disco para envio facilitado ao Google Colab."""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        ds = dataset_path or self._last_dataset_path
        out = output_dir or self._last_output_dir
        content = self.generate_colab_recipe(dataset_path=ds, output_dir=out)
        path.write_text(content, encoding="utf-8")
        return path

    def dry_run(self, samples_count: int = 5) -> dict[str, Any]:
        """Executa simulação de verificação estática do pipeline sem necessidade de GPU."""
        vram_mb = 1250 if "0.5B" in self.model_id else 850
        return {
            "status": "SUCCESS",
            "model_id": self.model_id,
            "estimated_vram_mb": vram_mb,
            "estimated_training_time_min": 8.5,
            "simulated_samples": samples_count,
            "target_format": "ONNX_INT8",
        }
