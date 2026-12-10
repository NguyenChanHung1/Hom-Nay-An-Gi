#!/usr/bin/env bash
# Overnight: continue GRPO v2 from its step-300 checkpoint to STEPS total, in runs/grpo_long
# (runs/grpo, the 300-step model, is left untouched), then evaluate on the test set.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/env.sh
STEPS=${STEPS:-800}
stamp() { date '+%F %T'; }
mkdir -p runs/grpo_long
[ -d runs/grpo_long/checkpoint-300 ] || [ -n "$(ls -d runs/grpo_long/checkpoint-* 2>/dev/null)" ] || cp -r runs/grpo/checkpoint-300 runs/grpo_long/
cp -n runs/grpo/reward_log.jsonl runs/grpo_long/reward_log.jsonl
echo "[$(stamp)] start grpo_long to $STEPS steps"
[ -d runs/grpo_long/adapter ] || .venv/bin/python scripts/train_grpo.py --steps "$STEPS" --out runs/grpo_long >> logs/grpo_long.log 2>&1
echo "[$(stamp)] start eval_grpo_long"
[ -f results/grpo_long.json ] || .venv/bin/python scripts/evaluate.py --name grpo_long --model runs/sft/merged \
  --lora runs/grpo_long/adapter --no-table --max-len 2048 >> logs/eval_grpo_long.log 2>&1
echo "[$(stamp)] continue_grpo done"
