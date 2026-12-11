#!/usr/bin/env bash
# After GRPO: merge the adapter, AWQ-quantize, serve with vLLM and benchmark end to end.
# Big intermediate (bf16 merged, ~6 GB) goes to $BIG (on /home), symlinked into runs/.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/env.sh
BIG=${BIG:-/home/hung/hom-nay-an-gi-runs}
NAME=${1:-grpo}                      # adapter dir under runs/
FINAL=${FINAL:-runs/final}           # output dir (bf16 symlink + awq)
BENCH=${BENCH:-latency}              # results/<BENCH>.json; best-of-N runs get _best<N>
CANDS=${CANDS:-1}                    # e.g. "1 4 8"
stamp() { date '+%F %T'; }

TAG=$(basename "$FINAL")
if [ ! -d "$FINAL/bf16" ]; then
  echo "[$(stamp)] merge $NAME -> $FINAL"
  mkdir -p "$FINAL" "$BIG"
  .venv/bin/python scripts/merge_lora.py --base runs/sft/merged --adapter "runs/$NAME/adapter" --out "$BIG/${TAG}_bf16" > "logs/${TAG}_merge.log" 2>&1
  ln -sfn "$BIG/${TAG}_bf16" "$FINAL/bf16"
fi
if [ ! -d "$FINAL/awq" ]; then
  echo "[$(stamp)] awq"
  .venv-quant/bin/python scripts/quantize_awq.py --model "$FINAL/bf16" --out "$FINAL/awq" > "logs/${TAG}_awq.log" 2>&1
fi

echo "[$(stamp)] serve + bench"
GPU_MEM=0.5 ./scripts/serve_model.sh "$FINAL/awq" > "logs/${TAG}_serve.log" 2>&1 &
SERVER=$!
trap 'kill $SERVER 2>/dev/null; wait $SERVER 2>/dev/null || true' EXIT
for _ in $(seq 1 90); do curl -sf localhost:8080/health >/dev/null && break; sleep 5; done
for c in $CANDS; do
  out=$BENCH; [ "$c" = 1 ] || out=${BENCH}_best$c
  echo "[$(stamp)] bench cand=$c -> results/$out.json"
  .venv/bin/python scripts/bench_latency.py --n 200 --cand "$c" --name "$out" >> "logs/${TAG}_bench.log" 2>&1
  cat "results/$out.json"
done
echo "[$(stamp)] finalize done"
