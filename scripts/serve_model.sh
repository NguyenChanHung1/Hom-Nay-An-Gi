#!/usr/bin/env bash
# Serve the final model with vLLM (OpenAI-compatible) on :8080, then point the API at it:
#   MODEL_URL=http://127.0.0.1:8080/v1/chat/completions uvicorn kitchen.api:app --host 0.0.0.0 --port 8000
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/env.sh
MODEL=${1:-runs/final/awq}
exec .venv/bin/vllm serve "$MODEL" --served-model-name hom-nay-an-gi --port 8080 \
  --max-model-len 1024 --gpu-memory-utilization ${GPU_MEM:-0.5} --enable-prefix-caching --seed 0
