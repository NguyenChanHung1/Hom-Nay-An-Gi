"""Collect results/*.json into one markdown comparison table (results/REPORT.md)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORDER = ["baseline_zeroshot", "baseline_fewshot", "sft", "grpo_v1", "grpo", "grpo_long", "baseline_solver"]
LABEL = {"baseline_zeroshot": "Base model, zero-shot", "baseline_fewshot": "Base model, few-shot (3 examples)",
         "sft": "SFT (QLoRA)", "grpo_v1": "SFT + GRPO v1 (before the reward fix)", "grpo": "SFT + GRPO v2 (300 steps)",
         "grpo_long": "SFT + GRPO v2 (800 steps, final)", "final_awq": "SFT + GRPO, AWQ 4-bit",
         "baseline_solver": "MILP solver (ceiling)"}
COLS = [("valid_json", "Valid JSON"), ("within_budget", "Within budget"), ("within_calories", "Calories ±10%"),
        ("within_protein", "Protein ±10%"), ("no_exclusion_hit", "No excluded food"),
        ("all_constraints_ok_feasible", "All constraints met (feasible)"), ("all_constraints_ok", "All constraints met (all)"),
        ("diverse", "No repeated food"), ("distinct_foods", "Distinct foods used"), ("mean_reward", "Mean reward"),
        ("latency_p50_s", "Latency p50, bf16 (s)")]

rows = []
for name in ORDER:
    p = ROOT / "results" / f"{name}.json"
    if p.exists():
        r = json.loads(p.read_text())
        dump = ROOT / "results" / f"{name}.jsonl"
        if dump.exists():
            used = set()
            for line in open(dump, encoding="utf-8"):
                c = json.loads(line)
                if c["v"]["valid_json"]:
                    used |= {i["id"] for meal in json.loads(c["output"].strip().strip("`").removeprefix("json")).values()
                             for i in meal}
            r["distinct_foods"] = len(used)
        rows.append((name, r))
lines = ["| System | " + " | ".join(c[1] for c in COLS) + " |", "|---" * (len(COLS) + 1) + "|"]
for name, r in rows:
    cells = []
    for k, _ in COLS:
        v = r.get(k)
        if v is None:
            cells.append("–")
        elif k == "distinct_foods":
            cells.append(f"{v}/92")
        elif k in ("mean_reward", "latency_p50_s"):
            cells.append(f"{v:.2f}")
        else:
            cells.append(f"{v:.1%}")
    lines.append(f"| {LABEL[name]} | " + " | ".join(cells) + " |")
LAT = [("GRPO v2, 800 steps (final)", "latency_long"), ("GRPO v2, 300 steps", "latency")]
lat_rows = [(model, json.loads((ROOT / "results" / f"{f}.json").read_text()))
            for model, base in LAT for f in (base, f"{base}_best4", f"{base}_best8")
            if (ROOT / "results" / f"{f}.json").exists()]
if lat_rows:
    lines += ["", "AWQ 4-bit on vLLM, one request at a time, all 200 test requests including the 20 hard ones:", "",
              "| Model | Generation | All constraints met | Within budget | p50 (s) | p95 (s) | Max (s) | Under 2 s |",
              "|---|---|---|---|---|---|---|---|"]
    for model, l in lat_rows:
        how = "greedy, 1 menu" if l.get("candidates", 1) == 1 else f"best-of-{l['candidates']} (verifier picks)"
        lines.append(f"| {model} | {how} | {l['all_constraints_ok']:.1%} | {l['within_budget']:.1%} | {l['p50_s']} | "
                     f"{l['p95_s']} | {l['max_s']} | {l['under_2s']:.0%} |")
out = "\n".join(lines) + "\n"
(ROOT / "results/REPORT.md").write_text(out, encoding="utf-8")
print(out)
