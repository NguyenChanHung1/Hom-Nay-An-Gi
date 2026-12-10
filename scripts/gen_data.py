"""Generate realistic requests and reference menus (from the MILP solver) for SFT / GRPO / eval.

Requests mimic what people actually type: round-ish numbers, personas (giảm cân, tăng cơ,
sinh viên tiết kiệm...), exclusions in mixed phrasing ("dị ứng tôm", "Hải sản", "lạc"),
occasional unknown terms. The eval split also keeps requests the solver could NOT satisfy
(tagged infeasible) so we measure behaviour on hard inputs too.
"""
import argparse
import json
import random
from multiprocessing import Pool
from pathlib import Path

from kitchen import solver
from kitchen.verifier import verify

ROOT = Path(__file__).resolve().parents[1]

PERSONAS = [  # (name, weight, kcal range, protein g/kg body weight range, body kg range, budget range VND)
    ("giam_can", 0.25, (1200, 1800), (1.2, 2.0), (50, 85), (60_000, 180_000)),
    ("duy_tri", 0.30, (1700, 2500), (0.8, 1.4), (45, 80), (70_000, 200_000)),
    ("tang_co", 0.20, (2300, 3300), (1.6, 2.2), (55, 90), (100_000, 300_000)),
    ("sinh_vien", 0.15, (1600, 2400), (0.8, 1.3), (45, 70), (40_000, 90_000)),
    ("nguoi_gia", 0.10, (1400, 1900), (1.0, 1.3), (45, 70), (60_000, 150_000)),
]
EXCLUSION_POOL = {  # term -> relative frequency
    "hải sản": 8, "Hải sản": 3, "tôm": 5, "dị ứng tôm": 3, "cua": 2, "mực": 2, "cá": 2, "cá hồi": 1,
    "đậu phộng": 6, "lạc": 2, "dị ứng đậu phộng": 3, "các loại hạt": 2, "hạt điều": 1,
    "sữa": 4, "lactose": 2, "không uống được sữa": 1, "phô mai": 1, "trứng": 3, "Trứng": 1,
    "gluten": 2, "bánh mì": 1, "đậu nành": 2, "đậu phụ": 1, "thịt heo": 3, "thịt lợn": 1, "heo": 1,
    "thịt bò": 3, "bò": 1, "thịt đỏ": 2, "gà": 1, "vịt": 2, "nấm": 3, "khổ qua": 3, "mướp đắng": 1,
    "cà tím": 2, "đậu bắp": 2, "hành": 1, "sầu riêng": 1, "rau mùi": 1, "đồ ngọt": 2, "kem": 1,
    "xôi": 1, "cơm": 1, "khoai": 1, "giò lụa": 1, "thịt": 1, "sữa chua": 1, "bơ": 1, "dứa": 1, "mè": 1,
}
TERMS, TERM_W = zip(*EXCLUSION_POOL.items())


def round_to(x, step):
    return int(round(x / step) * step)


def sample_request(rng):
    name, _, kcal, pkg, kg, bud = rng.choices(PERSONAS, weights=[p[1] for p in PERSONAS])[0]
    cal = rng.uniform(*kcal)
    cal = round_to(cal, rng.choice([100, 100, 50, 10, 1]))
    pro = rng.uniform(*pkg) * rng.uniform(*kg)
    pro = min(pro, cal * 0.38 / 4)                       # keep protein below ~38% of energy
    pro = round_to(pro, rng.choice([10, 5, 5, 1]))
    budget = round_to(rng.uniform(*bud), rng.choice([10_000, 10_000, 5_000, 1_000]))
    n_exc = rng.choices([0, 1, 2, 3, 4], weights=[30, 30, 22, 12, 6])[0]
    exc = []
    while len(exc) < n_exc:
        t = rng.choices(TERMS, weights=TERM_W)[0]
        if t not in exc:
            exc.append(t)
    req = {"target_calories": cal, "target_protein": pro, "max_budget": budget, "exclusions": exc}
    return name, req


def work(args):
    idx, seed = args
    rng = random.Random(seed)
    persona, req = sample_request(rng)
    menu = solver.plan(req, seed=seed, tries=60)
    rec = {"id": f"r{seed}", "persona": persona, "request": req, "answer": None, "reward": None}
    if menu is not None:
        ans = solver.dumps(menu)
        v = verify(req, ans)
        rec.update(answer=ans, reward=v["reward"], stage=v["stage"])
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=6000)
    ap.add_argument("--seed", type=int, default=20261210)
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    seeds = [(i, a.seed + i) for i in range(a.n)]
    with Pool(a.workers) as pool:
        recs = pool.map(work, seeds, chunksize=20)
    ok = [r for r in recs if r["answer"] and r["stage"] == "ok" and r["reward"] >= 0.1]
    bad = [r for r in recs if r not in ok]
    rng = random.Random(a.seed)
    rng.shuffle(ok)
    rng.shuffle(bad)
    # test: 200 cases (180 solvable + up to 20 the solver could not satisfy), val 150, GRPO prompts 1200, rest SFT
    test = ok[:180] + [dict(r, tag="infeasible") for r in bad[:20]]
    val, grpo, sft = ok[180:330], ok[330:1530], ok[1530:]
    out = ROOT / "data/processed"
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in [("sft", sft), ("val", val), ("grpo", grpo), ("test", test)]:
        with open(out / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"generated {len(recs)}: solvable {len(ok)}, unsolved/low {len(bad)} -> "
          f"sft {len(sft)}, val {len(val)}, grpo {len(grpo)}, test {len(test)}")


if __name__ == "__main__":
    main()
