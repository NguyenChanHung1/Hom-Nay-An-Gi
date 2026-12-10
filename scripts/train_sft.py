"""Phase 1: QLoRA SFT of Qwen2.5-Coder-3B-Instruct on (request -> compact menu JSON) pairs.

Loss is on the assistant completion only. Saves the LoRA adapter and a merged bf16 model
(the merged model is the starting point for GRPO and for serving).
"""
import argparse
import json
import sys
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig, PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from trl import SFTConfig, SFTTrainer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kitchen import prompts  # noqa: E402


def rows(split):
    out = []
    for line in open(ROOT / f"data/processed/{split}.jsonl", encoding="utf-8"):
        r = json.loads(line)
        m = prompts.messages(r["request"], r["answer"], with_table=False)
        out.append({"prompt": m[:2], "completion": m[2:]})
    return Dataset.from_list(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="unsloth/Qwen2.5-Coder-3B-Instruct")
    ap.add_argument("--out", default=str(ROOT / "runs/sft"))
    ap.add_argument("--epochs", type=float, default=1.0)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--bs", type=int, default=4)
    ap.add_argument("--accum", type=int, default=4)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--max-steps", type=int, default=-1)
    a = ap.parse_args()

    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForCausalLM.from_pretrained(
        a.model, dtype=torch.bfloat16, attn_implementation="sdpa",
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                               bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_use_double_quant=True))
    cfg = SFTConfig(
        output_dir=a.out, num_train_epochs=a.epochs, max_steps=a.max_steps, learning_rate=a.lr,
        per_device_train_batch_size=a.bs, gradient_accumulation_steps=a.accum, per_device_eval_batch_size=a.bs,
        lr_scheduler_type="cosine", warmup_steps=10, weight_decay=0.0, bf16=True,
        gradient_checkpointing=True, max_length=1024, completion_only_loss=True,
        logging_steps=5, eval_strategy="steps", eval_steps=50, save_strategy="steps", save_steps=50,
        save_total_limit=3, report_to="none", seed=0, dataloader_num_workers=2,
    )
    lora = LoraConfig(r=a.rank, lora_alpha=2 * a.rank, lora_dropout=0.05, bias="none", task_type="CAUSAL_LM",
                      target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
    trainer = SFTTrainer(model=model, args=cfg, train_dataset=rows("sft"), eval_dataset=rows("val"),
                         processing_class=tok, peft_config=lora)
    trainer.train()
    adapter = Path(a.out) / "adapter"
    trainer.save_model(str(adapter))
    tok.save_pretrained(str(adapter))

    # merge into a bf16 copy of the base model (not the 4-bit one) for GRPO / vLLM serving
    del trainer, model
    torch.cuda.empty_cache()
    base = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16)
    merged = PeftModel.from_pretrained(base, str(adapter)).merge_and_unload()
    merged.save_pretrained(str(Path(a.out) / "merged"), safe_serialization=True)
    tok.save_pretrained(str(Path(a.out) / "merged"))
    print("saved", adapter, Path(a.out) / "merged")


if __name__ == "__main__":
    main()
