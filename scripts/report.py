"""Collect results/*.json into one markdown comparison table (results/REPORT.md)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORDER = ["baseline_zeroshot", "baseline_fewshot", "sft", "grpo_v1", "grpo", "final_awq", "baseline_solver"]
LABEL = {"baseline_zeroshot": "Mô hình gốc, zero-shot", "baseline_fewshot": "Mô hình gốc, few-shot (3 ví dụ)",
         "sft": "SFT (QLoRA)", "grpo_v1": "SFT + GRPO v1 (trước khi sửa reward)", "grpo": "SFT + GRPO v2", "final_awq": "SFT + GRPO, AWQ 4-bit",
         "baseline_solver": "Bộ giải MILP (trần)"}
COLS = [("valid_json", "JSON hợp lệ"), ("within_budget", "Trong ngân sách"), ("within_calories", "Calo ±10%"),
        ("within_protein", "Protein ±10%"), ("no_exclusion_hit", "Không món loại trừ"),
        ("all_constraints_ok_feasible", "Đạt mọi ràng buộc (ca khả thi)"), ("all_constraints_ok", "Đạt mọi ràng buộc (tất cả)"),
        ("diverse", "Không lặp món"), ("distinct_foods", "Số món khác nhau dùng"), ("mean_reward", "Reward TB"),
        ("latency_p50_s", "Độ trễ p50 (s)")]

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
lines = ["| Hệ thống | " + " | ".join(c[1] for c in COLS) + " |", "|---" * (len(COLS) + 1) + "|"]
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
lat = ROOT / "results/latency.json"
if lat.exists():
    l = json.loads(lat.read_text())
    lines += ["", f"Độ trễ đầu-cuối qua vLLM server, từng yêu cầu một, n={l['n']}: p50 {l['p50_s']}s, p95 {l['p95_s']}s, "
              f"{l['under_2s']:.0%} dưới 2 giây, {l['tokens_per_s']} token/s."]
out = "\n".join(lines) + "\n"
(ROOT / "results/REPORT.md").write_text(out, encoding="utf-8")
print(out)
