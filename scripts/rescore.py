"""Re-verify saved outputs (results/<name>.jsonl) with the current verifier and refresh the summary,
keeping latency / run metadata. Used after a reward change so every row is scored the same way."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from evaluate import summarize  # noqa: E402
from kitchen.verifier import verify  # noqa: E402

for name in sys.argv[1:]:
    rows = [json.loads(line) for line in open(ROOT / f"results/{name}.jsonl", encoding="utf-8")]
    for r in rows:
        r["v"] = verify(r["request"], r["output"])
    old = json.loads((ROOT / f"results/{name}.json").read_text())
    new = summarize(rows, [])
    for k in ("latency_p50_s", "latency_p95_s"):
        new[k] = old.get(k)
    old.update(new)
    (ROOT / f"results/{name}.json").write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(ROOT / f"results/{name}.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(name, "mean_reward", old["mean_reward"], "ok_feasible", old["all_constraints_ok_feasible"])
