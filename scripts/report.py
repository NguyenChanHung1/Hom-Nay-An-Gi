"""Collect results/*.json into one markdown comparison table (results/REPORT.md)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORDER = ["baseline_zeroshot", "baseline_fewshot", "sft", "grpo_v1", "grpo", "grpo_long", "baseline_solver"]
LABEL = {"baseline_zeroshot": "Mô hình gốc, zero-shot", "baseline_fewshot": "Mô hình gốc, few-shot (3 ví dụ)",
         "sft": "SFT (QLoRA)", "grpo_v1": "SFT + GRPO v1 (trước khi sửa reward)", "grpo": "SFT + GRPO v2 (300 bước)", "grpo_long": "SFT + GRPO v2 (800 bước)", "final_awq": "SFT + GRPO, AWQ 4-bit",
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
LAT = [("GRPO v2 800 bước (bản cuối)", "latency_long"), ("GRPO v2 300 bước", "latency")]
lat_rows = [(model, json.loads((ROOT / "results" / f"{f}.json").read_text()))
            for model, base in LAT for f in (base, f"{base}_best4", f"{base}_best8")
            if (ROOT / "results" / f"{f}.json").exists()]
if lat_rows:
    lines += ["", "AWQ 4-bit trên vLLM, gửi từng yêu cầu một, cả 200 ca test kể cả 20 ca khó:", "",
              "| Mô hình | Cách sinh | Đạt mọi ràng buộc | Trong ngân sách | p50 (s) | p95 (s) | Tối đa (s) | Dưới 2 s |",
              "|---|---|---|---|---|---|---|---|"]
    for model, l in lat_rows:
        how = "greedy, 1 phương án" if l.get("candidates", 1) == 1 else f"best-of-{l['candidates']} (Verifier chọn)"
        lines.append(f"| {model} | {how} | {l['all_constraints_ok']:.1%} | {l['within_budget']:.1%} | {l['p50_s']} | "
                     f"{l['p95_s']} | {l['max_s']} | {l['under_2s']:.0%} |")
out = "\n".join(lines) + "\n"
(ROOT / "results/REPORT.md").write_text(out, encoding="utf-8")
print(out)
