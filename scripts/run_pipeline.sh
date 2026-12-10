#!/usr/bin/env bash
# Overnight chain: few-shot baseline -> SFT -> eval SFT -> GRPO -> eval GRPO.
# Each stage logs to logs/<stage>.log; a stage whose output already exists is skipped,
# so the script can be re-run after a crash.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
source scripts/env.sh
GRPO_STEPS=${GRPO_STEPS:-300}
stamp() { date '+%F %T'; }
run() { local name=$1; shift; echo "[$(stamp)] start $name"; "$@" >> "logs/$name.log" 2>&1; echo "[$(stamp)] done  $name"; }

[ -f results/baseline_fewshot.json ] || run eval_fewshot $PY scripts/evaluate.py --name baseline_fewshot --fewshot 3 --max-len 4096
[ -d runs/sft/merged ] || run sft $PY scripts/train_sft.py
[ -f results/sft.json ] || run eval_sft $PY scripts/evaluate.py --name sft --model runs/sft/merged --no-table --max-len 2048
[ -d runs/grpo/adapter ] || run grpo $PY scripts/train_grpo.py --steps "$GRPO_STEPS" --out runs/grpo
[ -f results/grpo.json ] || run eval_grpo $PY scripts/evaluate.py --name grpo --model runs/sft/merged --lora runs/grpo/adapter --no-table --max-len 2048
echo "[$(stamp)] pipeline finished"
