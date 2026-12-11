#!/usr/bin/env bash
# Offline overnight chain (no network needed): wait for the GRPO continuation + eval to finish,
# then merge/AWQ/bench the 800-step model into runs/final_long (runs/final, the 300-step model, is kept).
set -euo pipefail
cd "$(dirname "$0")/.."
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1
stamp() { date '+%F %T'; }
WAIT_PID=${1:-}
if [ -n "$WAIT_PID" ]; then
  echo "[$(stamp)] waiting for pid $WAIT_PID"
  while kill -0 "$WAIT_PID" 2>/dev/null; do sleep 30; done
fi
[ -f results/grpo_long.json ] && [ -d runs/grpo_long/adapter ] || { echo "[$(stamp)] grpo_long missing, abort"; exit 1; }
echo "[$(stamp)] finalize grpo_long"
FINAL=runs/final_long BENCH=latency_long CANDS="1 4 8" ./scripts/finalize.sh grpo_long
echo "[$(stamp)] overnight done"
