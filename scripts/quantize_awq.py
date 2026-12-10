"""AWQ 4-bit (W4A16, group 128) quantization of the final model for fast vLLM serving.

Runs in the separate .venv-quant (llm-compressor), calibrated on real training prompts +
reference answers in the exact chat format the model sees at inference.

  .venv-quant/bin/python scripts/quantize_awq.py --model runs/final/bf16 --out runs/final/awq
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from datasets import Dataset  # noqa: E402
from llmcompressor import oneshot  # noqa: E402
from llmcompressor.modifiers.quantization import QuantizationModifier  # noqa: E402
from llmcompressor.modifiers.transform.awq import AWQModifier  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402

from kitchen import prompts  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--n", type=int, default=256)
a = ap.parse_args()

tok = AutoTokenizer.from_pretrained(a.model)
model = AutoModelForCausalLM.from_pretrained(a.model, dtype="auto")
texts = []
for line in open(ROOT / "data/processed/sft.jsonl", encoding="utf-8"):
    r = json.loads(line)
    texts.append(tok.apply_chat_template(prompts.messages(r["request"], r["answer"], with_table=False), tokenize=False))
    if len(texts) >= a.n:
        break
ds = Dataset.from_dict({"text": texts})
recipe = [AWQModifier(duo_scaling="both"),
          QuantizationModifier(ignore=["lm_head"], scheme="W4A16_ASYM", targets=["Linear"])]
oneshot(model=model, tokenizer=tok, dataset=ds, recipe=recipe, max_seq_length=512, num_calibration_samples=len(texts))
model.save_pretrained(a.out, save_compressed=True)
tok.save_pretrained(a.out)
print("quantized ->", a.out)
