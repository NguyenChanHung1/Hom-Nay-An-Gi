#!/usr/bin/env bash
# After GRPO: merge the adapter, AWQ-quantize, serve with vLLM and benchmark end to end.
# Big intermediate (bf16 merged, ~6 GB) goes to $BIG (on /home), symlinked into runs/.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/env.sh
BIG=${BIG:-/home/hung/hom-nay-an-gi-runs}
NAME=${1:-grpo}                      # adapter dir under runs/
stamp() { date '+%F %T'; }

if [ ! -d runs/final/bf16 ]; then
  echo "[$(stamp)] merge"
  mkdir -p runs/final "$BIG"
  .venv/bin/python scripts/merge_lora.py --base runs/sft/merged --adapter "runs/$NAME/adapter" --out "$BIG/final_bf16" > logs/final_merge.log 2>&1
  ln -sfn "$BIG/final_bf16" runs/final/bf16
fi
if [ ! -d runs/final/awq ]; then
  echo "[$(stamp)] awq"
  .venv-quant/bin/python scripts/quantize_awq.py --model runs/final/bf16 --out runs/final/awq > logs/final_awq.log 2>&1
fi

echo "[$(stamp)] serve + bench"
GPU_MEM=0.5 ./scripts/serve_model.sh runs/final/awq > logs/final_serve.log 2>&1 &
SERVER=$!
trap 'kill $SERVER 2>/dev/null; wait $SERVER 2>/dev/null || true' EXIT
for _ in $(seq 1 90); do curl -sf localhost:8080/health >/dev/null && break; sleep 5; done
.venv/bin/python scripts/bench_latency.py --n 200 --name latency > logs/final_bench.log 2>&1
cat results/latency.json
echo "[$(stamp)] finalize done"
