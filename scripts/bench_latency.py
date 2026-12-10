"""End-to-end single-user latency against a running OpenAI-compatible server (MODEL_URL).

Sends test requests one at a time (what one app user experiences), greedy decoding,
and checks every answer with the verifier.
  MODEL_URL=http://127.0.0.1:8080/v1/chat/completions python scripts/bench_latency.py --n 50
"""
import argparse
import json
import os
import statistics
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kitchen import prompts  # noqa: E402
from kitchen.verifier import select_best, verify  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=50)
ap.add_argument("--name", default="latency")
ap.add_argument("--cand", type=int, default=1, help="best-of-N: sample N at T=0.7, keep the verifier's best")
a = ap.parse_args()
url = os.environ.get("MODEL_URL", "http://127.0.0.1:8080/v1/chat/completions")
cases = [json.loads(line) for line in open(ROOT / "data/processed/test.jsonl", encoding="utf-8")][: a.n]


def call(req):
    body = {"model": "hom-nay-an-gi", "messages": prompts.messages(req, with_table=False), "max_tokens": 400,
            "temperature": 0.0 if a.cand == 1 else 0.7, "n": a.cand, "seed": 0}
    r = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=60) as f:
        out = json.load(f)
    texts = [c["message"]["content"] for c in out["choices"]]
    best, _ = select_best(req, texts)   # the verifier's pick is part of the latency
    return best, out["usage"]["completion_tokens"] // a.cand


call(cases[0]["request"])  # warm-up
lat, toks, ok, budget = [], [], 0, 0
for c in cases:
    t = time.perf_counter()
    text, n = call(c["request"])
    lat.append(time.perf_counter() - t)
    toks.append(n)
    v = verify(c["request"], text)
    ok += v["stage"] == "ok"
    budget += bool(v.get("within_budget"))
lat.sort()
res = {"n": len(cases), "p50_s": round(lat[len(lat) // 2], 3), "p95_s": round(lat[int(0.95 * (len(lat) - 1))], 3),
       "max_s": round(lat[-1], 3), "under_2s": round(sum(x < 2 for x in lat) / len(lat), 3),
       "mean_tokens": round(statistics.mean(toks), 1), "tokens_per_s": round(sum(toks) / sum(lat), 1),
       "all_constraints_ok": round(ok / len(cases), 3), "within_budget": round(budget / len(cases), 3),
       "candidates": a.cand}
(ROOT / "results" / f"{a.name}.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
