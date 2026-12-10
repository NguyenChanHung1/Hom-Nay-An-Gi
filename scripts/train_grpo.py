"""Phase 2: GRPO on top of the merged SFT model, reward = kitchen.verifier (deterministic, offline).

G completions per prompt; group-normalised advantages; new LoRA on the bf16 SFT model.
Generation uses HF generate (vLLM colocation does not fit next to a bf16 3B policy in 16 GB).
"""
import argparse
import json
import sys
from pathlib import Path

import torch
from datasets import Dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import GRPOConfig, GRPOTrainer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kitchen import prompts  # noqa: E402
from kitchen.verifier import verify  # noqa: E402

STATS = {"path": ROOT / "runs/grpo/reward_log.jsonl"}


def dataset(limit=None):
    out = []
    for line in open(ROOT / "data/processed/grpo.jsonl", encoding="utf-8"):
        r = json.loads(line)
        out.append({"prompt": prompts.messages(r["request"], with_table=False), "request": json.dumps(r["request"], ensure_ascii=False)})
    return Dataset.from_list(out[:limit])


def _text(c):
    return c[0]["content"] if isinstance(c, list) else c


def verifier_reward(prompts, completions, request, **kw):
    scores = []
    with open(STATS["path"], "a", encoding="utf-8") as f:
        for comp, req in zip(completions, request):
            v = verify(json.loads(req), _text(comp))
            scores.append(float(v["reward"]))
            f.write(json.dumps({"stage": v["stage"], "reward": v["reward"], "budget": v.get("within_budget"),
                                "cal": v.get("within_calories"), "pro": v.get("within_protein"), "why": v["violations"][:1],
                                "head": _text(comp)[:80]}, ensure_ascii=False) + "\n")
    return scores


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=str(ROOT / "runs/sft/merged"))
    ap.add_argument("--out", default=str(ROOT / "runs/grpo"))
    ap.add_argument("--steps", type=int, default=300)
    ap.add_argument("--g", type=int, default=8)
    ap.add_argument("--prompts-per-step", type=int, default=2)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--rank", type=int, default=16)
    ap.add_argument("--beta", type=float, default=0.05)
    ap.add_argument("--temperature", type=float, default=0.8)
    a = ap.parse_args()
    STATS["path"] = Path(a.out) / "reward_log.jsonl"
    STATS["path"].parent.mkdir(parents=True, exist_ok=True)

    tok = AutoTokenizer.from_pretrained(a.model)
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(a.model, dtype=torch.bfloat16, attn_implementation="sdpa")
    cfg = GRPOConfig(
        output_dir=a.out, max_steps=a.steps, learning_rate=a.lr, lr_scheduler_type="constant_with_warmup",
        warmup_steps=10, per_device_train_batch_size=a.g, gradient_accumulation_steps=a.prompts_per_step,
        num_generations=a.g, max_completion_length=320, temperature=a.temperature, top_p=1.0, beta=a.beta,
        loss_type="dapo", scale_rewards="group", mask_truncated_completions=True, bf16=True,
        gradient_checkpointing=True, logging_steps=1, save_steps=25, save_total_limit=6, report_to="none",
        log_completions=False, remove_unused_columns=False, seed=0, max_grad_norm=1.0,
    )
    lora = LoraConfig(r=a.rank, lora_alpha=2 * a.rank, lora_dropout=0.0, bias="none", task_type="CAUSAL_LM",
                      target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
    trainer = GRPOTrainer(model=model, reward_funcs=verifier_reward, args=cfg, train_dataset=dataset(),
                          processing_class=tok, peft_config=lora)
    # resume from the newest checkpoint in --out if there is one (adapter, optimizer, scheduler, RNG)
    ckpts = sorted(Path(a.out).glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[1]))
    if ckpts:
        print("resuming from", ckpts[-1])
    trainer.train(resume_from_checkpoint=str(ckpts[-1]) if ckpts else None)
    trainer.save_model(str(Path(a.out) / "adapter"))
    tok.save_pretrained(str(Path(a.out) / "adapter"))
    print("saved", Path(a.out) / "adapter")


if __name__ == "__main__":
    main()
