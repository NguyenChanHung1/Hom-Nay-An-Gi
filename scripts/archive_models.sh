#!/usr/bin/env bash
# Upload trained models to Google Drive (rclone remote gdrive:), verify by checksum, and only then
# delete the local copy. Kept locally: the final AWQ model (runs/final/awq) and the small LoRA adapters.
# Restore one with:  rclone copy gdrive:hom-nay-an-gi/models/<name> <dir>
set -uo pipefail
cd "$(dirname "$0")/.."
DST=gdrive:hom-nay-an-gi/models
BIG=${BIG:-$HOME/hom-nay-an-gi-runs}
stamp() { date '+%F %T'; }
# name on Drive | local path | delete locally after a verified upload (1/0)
ITEMS=(
  "grpo_v2_800_awq|runs/final/awq|0"
  "grpo_v2_800_bf16|$BIG/final_long_bf16|1"
  "grpo_v2_300_awq|runs/final_v2_300/awq|1"
  "grpo_v2_300_bf16|$BIG/final_bf16|1"
  "grpo_v1_bf16|$BIG/grpo_v1_bf16|1"
  "sft_merged_bf16|$BIG/runs_sft_merged|1"
  "adapters/sft|runs/sft/adapter|0"
  "adapters/grpo_v1|runs/grpo_v1/adapter|0"
  "adapters/grpo_v2_300|runs/grpo/adapter|0"
  "adapters/grpo_v2_800|runs/grpo_long/adapter|0"
  "checkpoints/grpo_v2_300|runs/grpo/checkpoint-300|1"
  "checkpoints/grpo_v2_800|runs/grpo_long/checkpoint-800|1"
)
fail=0
for it in "${ITEMS[@]}"; do
  IFS='|' read -r name src del <<< "$it"
  [ -d "$src" ] || { echo "[$(stamp)] skip $name (no $src)"; continue; }
  echo "[$(stamp)] upload $src -> $DST/$name"
  if rclone copy --checksum --transfers 4 "$src" "$DST/$name" && rclone check --one-way "$src" "$DST/$name"; then
    echo "[$(stamp)] verified $name"
    if [ "$del" = 1 ]; then rm -rf "$src"; echo "[$(stamp)] deleted local $src"; fi
  else
    echo "[$(stamp)] FAILED $name, local copy kept"; fail=1
  fi
done
# symlinks that pointed at deleted copies
for l in runs/grpo_v1_bf16 runs/sft/merged runs/final/bf16 runs/final_v2_300/bf16; do
  [ -L "$l" ] && [ ! -e "$l" ] && rm "$l" && echo "removed dangling link $l"
done
echo "[$(stamp)] archive done (fail=$fail)"
