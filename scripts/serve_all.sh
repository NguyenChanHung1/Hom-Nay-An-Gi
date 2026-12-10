#!/usr/bin/env bash
# Start the whole backend for the app, detached from the terminal:
#   vLLM (final AWQ model) on :8080  +  FastAPI (kitchen.api) on :8000 pointed at it.
#   ./scripts/serve_all.sh          start
#   ./scripts/serve_all.sh stop     stop both
set -euo pipefail
cd "$(dirname "$0")/.."
PIDS=logs/serve_all.pids

if [ "${1:-}" = "stop" ]; then
  [ -f "$PIDS" ] && while read -r p; do kill "$p" 2>/dev/null || true; done < "$PIDS"
  rm -f "$PIDS"; echo "stopped"; exit 0
fi

MODEL=${MODEL:-runs/final/awq}
setsid nohup ./scripts/serve_model.sh "$MODEL" > logs/vllm_server.log 2>&1 < /dev/null &
echo $! > "$PIDS"
for _ in $(seq 1 90); do curl -sf localhost:8080/health >/dev/null && break; sleep 5; done
curl -sf localhost:8080/health >/dev/null || { echo "vLLM did not come up, see logs/vllm_server.log"; exit 1; }

MODEL_URL=http://127.0.0.1:8080/v1/chat/completions MODEL_CANDIDATES=${MODEL_CANDIDATES:-1} \
  setsid nohup .venv/bin/uvicorn kitchen.api:app --host 0.0.0.0 --port 8000 > logs/api.log 2>&1 < /dev/null &
echo $! >> "$PIDS"
for _ in $(seq 1 30); do curl -sf localhost:8000/health >/dev/null && break; sleep 1; done
curl -s localhost:8000/health; echo
echo "API on http://$(hostname -I | awk '{print $1}'):8000  (set this as the base URL in the app)"
