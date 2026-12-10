"""Evaluate a menu generator on data/processed/test.jsonl with the verifier.

Engines:
  --engine solver                      MILP reference planner (ceiling)
  --engine vllm --model PATH [--lora DIR] [--fewshot K]   LLM via vLLM, greedy decoding

Writes results/<name>.json (summary) and results/<name>.jsonl (per case), prints a table.
"""
import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kitchen import prompts, solver  # noqa: E402
from kitchen.verifier import verify  # noqa: E402


def load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8")]


def fewshot_messages(request, shots):
    msgs = [{"role": "system", "content": prompts.system_prompt()}]
    for s in shots:
        msgs += [{"role": "user", "content": prompts.user_prompt(s["request"])},
                 {"role": "assistant", "content": s["answer"]}]
    msgs.append({"role": "user", "content": prompts.user_prompt(request)})
    return msgs


def run_vllm(cases, a):
    from vllm import LLM, SamplingParams
    from vllm.lora.request import LoRARequest

    llm = LLM(a.model, max_model_len=a.max_len, gpu_memory_utilization=a.gpu_mem, enable_lora=bool(a.lora),
              max_lora_rank=64, seed=0, enable_prefix_caching=True)
    sp = SamplingParams(temperature=0.0, max_tokens=a.max_tokens)
    lora = LoRARequest("adapter", 1, a.lora) if a.lora else None
    shots = load(ROOT / "data/processed/val.jsonl")[:a.fewshot] if a.fewshot else []
    convs = [fewshot_messages(c["request"], shots) if shots else prompts.messages(c["request"], with_table=not a.no_table)
             for c in cases]
    # batch throughput run
    t0 = time.perf_counter()
    outs = llm.chat(convs, sp, lora_request=lora, use_tqdm=True)
    batch_s = time.perf_counter() - t0
    texts = [o.outputs[0].text for o in outs]
    ntok = [len(o.outputs[0].token_ids) for o in outs]
    # single-request latency (what one app user waits), on the first N cases
    lat = []
    for conv in convs[:a.latency_n]:
        t = time.perf_counter()
        llm.chat([conv], sp, lora_request=lora, use_tqdm=False)
        lat.append(time.perf_counter() - t)
    return texts, ntok, lat, batch_s


def run_solver(cases):
    texts, lat = [], []
    for c in cases:
        t = time.perf_counter()
        m = solver.plan(c["request"], seed=12345)
        lat.append(time.perf_counter() - t)
        texts.append(solver.dumps(m) if m else "")
    return texts, [0] * len(cases), lat, sum(lat)


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))] if xs else None


def summarize(rows, lat):
    n = len(rows)

    def rate(key, subset=None):
        s = rows if subset is None else subset
        return round(sum(1 for r in s if r["v"].get(key)) / max(1, len(s)), 4)

    feas = [r for r in rows if r.get("tag") != "infeasible"]
    return {
        "n": n,
        "valid_json": rate("valid_json"),
        "within_budget": rate("within_budget"),
        "within_calories": rate("within_calories"),
        "within_protein": rate("within_protein"),
        "no_exclusion_hit": round(sum(1 for r in rows if r["v"]["valid_json"] and not r["v"].get("exclusion_hits"))
                                  / n, 4),
        "all_constraints_ok": round(sum(1 for r in rows if r["v"]["stage"] == "ok") / n, 4),
        "all_constraints_ok_feasible": round(sum(1 for r in feas if r["v"]["stage"] == "ok") / max(1, len(feas)), 4),
        "diverse": rate("diverse"),
        "mean_reward": round(statistics.mean(r["v"]["reward"] for r in rows), 4),
        "stages": {s: sum(1 for r in rows if r["v"]["stage"] == s) for s in ("ok", "hard", "safety", "schema")},
        "latency_p50_s": round(pct(lat, 50), 3) if lat else None,
        "latency_p95_s": round(pct(lat, 95), 3) if lat else None,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--engine", choices=["vllm", "solver"], default="vllm")
    ap.add_argument("--model", default="unsloth/Qwen2.5-Coder-3B-Instruct")
    ap.add_argument("--lora")
    ap.add_argument("--fewshot", type=int, default=0)
    ap.add_argument("--no-table", action="store_true", help="short prompt (fine-tuned models)")
    ap.add_argument("--split", default="test")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--max-len", type=int, default=6144)
    ap.add_argument("--max-tokens", type=int, default=400)
    ap.add_argument("--gpu-mem", type=float, default=0.85)
    ap.add_argument("--latency-n", type=int, default=30)
    a = ap.parse_args()

    cases = load(ROOT / f"data/processed/{a.split}.jsonl")[: a.limit]
    if a.engine == "solver":
        texts, ntok, lat, total = run_solver(cases)
    else:
        texts, ntok, lat, total = run_vllm(cases, a)

    rows = []
    for c, t, k in zip(cases, texts, ntok):
        v = verify(c["request"], t)
        rows.append({"id": c["id"], "tag": c.get("tag", "ok"), "persona": c.get("persona"),
                     "request": c["request"], "output": t, "tokens": k, "v": v})
    summary = summarize(rows, lat)
    summary.update(name=a.name, engine=a.engine, model=a.model, lora=a.lora, fewshot=a.fewshot, table=not a.no_table,
                   split=a.split, batch_seconds=round(total, 1),
                   mean_output_tokens=round(statistics.mean(ntok), 1) if any(ntok) else None)
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    (out / f"{a.name}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(out / f"{a.name}.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
