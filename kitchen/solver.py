"""Reference planner: random realistic meal templates + a small MILP for the gram amounts.

Used for (1) synthetic SFT data, (2) the "ceiling" baseline, (3) the API fallback engine.
Deterministic for a given seed.
"""
import json
import random

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from . import db
from .verifier import verify

# share of the day's calories each meal may take
MEAL_SHARE = {"breakfast": (0.15, 0.35), "lunch": (0.25, 0.45), "dinner": (0.25, 0.45), "snack": (0.0, 0.20)}


def _pick(rng, pool, cats, used):
    c = [f for f in pool if f["category"] in cats and f["id"] not in used]
    if not c:
        return None
    f = rng.choice(c)
    used.add(f["id"])
    return f


def sample_template(rng, allowed, protein_share):
    """Choose which foods go in which meal (no amounts yet). No food repeats in the day."""
    used, tpl = set(), {}
    slot = {m: [f for f in allowed if m in f["slots"]] for m in db.MEALS}
    rich = protein_share > 0.24  # high-protein days need protein in more places

    b = [_pick(rng, slot["breakfast"], {"carb"}, used),
         _pick(rng, slot["breakfast"], {"protein", "dairy"} if rich else {"protein", "dairy", "nut", "legume"}, used)]
    if rng.random() < 0.6:
        b.append(_pick(rng, slot["breakfast"], {"fruit", "dairy", "veg", "nut"}, used))
    tpl["breakfast"] = b
    for meal in ("lunch", "dinner"):
        m = [_pick(rng, slot[meal], {"carb"}, used),
             _pick(rng, slot[meal], {"protein"} if rich or rng.random() < 0.85 else {"legume", "protein"}, used),
             _pick(rng, slot[meal], {"veg"}, used)]
        r = rng.random()
        if r < 0.45:
            m.append(_pick(rng, slot[meal], {"fat"}, used))
        elif r < 0.65:
            m.append(_pick(rng, slot[meal], {"veg"}, used))
        elif r < 0.85:
            m.append(_pick(rng, slot[meal], {"protein", "legume"}, used))
        tpl[meal] = m
    s = []
    if rng.random() < 0.92:
        s.append(_pick(rng, slot["snack"], {"dairy", "protein"} if rich else {"fruit", "dairy", "nut", "snack", "carb"}, used))
        if rng.random() < 0.45:
            s.append(_pick(rng, slot["snack"], {"fruit", "nut", "snack", "dairy"}, used))
    tpl["snack"] = s
    tpl = {m: [f for f in v if f] for m, v in tpl.items()}
    if any(not tpl[m] for m in ("breakfast", "lunch", "dinner")):
        return None
    return tpl


def solve_amounts(tpl, cal, pro, budget):
    """Integer program over portion sizes. Returns compact menu dict or None if infeasible."""
    items = [(m, f) for m in db.MEALS for f in tpl[m]]
    n = len(items)
    unit = np.array([5.0 if f["min_g"] % 10 else 10.0 for _, f in items])
    kcal = np.array([f["kcal"] for _, f in items]) * unit / 100
    prot = np.array([f["protein"] for _, f in items]) * unit / 100
    cost = np.array([f["price"] for _, f in items]) * unit / 100
    # variables: n portion counts, then d_cal, d_pro (absolute deviations)
    c = np.concatenate([1e-3 * cost / budget, [1.0 / cal, 1.0 / pro]])
    z = np.zeros(n)
    A, lo, hi = [], [], []

    def add(row, l, h):
        A.append(row); lo.append(l); hi.append(h)

    add(np.concatenate([kcal, [-1, 0]]), -np.inf, cal)   # kcal - d_cal <= target
    add(np.concatenate([kcal, [1, 0]]), cal, np.inf)     # kcal + d_cal >= target
    add(np.concatenate([prot, [0, -1]]), -np.inf, pro)
    add(np.concatenate([prot, [0, 1]]), pro, np.inf)
    add(np.concatenate([cost, [0, 0]]), -np.inf, budget)
    for meal, (a, b) in MEAL_SHARE.items():
        row = np.concatenate([np.where([m == meal for m, _ in items], kcal, z), [0, 0]])
        if row.any():
            add(row, a * cal, b * cal)
    lb = np.concatenate([[np.ceil(f["min_g"] / u) for (_, f), u in zip(items, unit)], [0, 0]])
    ub = np.concatenate([[np.floor(f["max_g"] / u) for (_, f), u in zip(items, unit)], [np.inf, np.inf]])
    res = milp(c, constraints=LinearConstraint(np.array(A), lo, hi), bounds=Bounds(lb, ub),
               integrality=np.concatenate([np.ones(n), [0, 0]]), options={"time_limit": 2.0})
    if res.x is None:
        return None
    menu = {m: [] for m in db.MEALS}
    for (m, f), x, u in zip(items, res.x[:n], unit):
        menu[m].append({"id": f["id"], "g": int(round(x) * u)})
    return menu


def plan(request, seed=0, tries=40, good_enough=0.17):
    """Best menu found for a request, or None. `good_enough` is a reward at which we stop early."""
    cal, pro, bud = float(request["target_calories"]), float(request["target_protein"]), float(request["max_budget"])
    banned, _ = db.resolve_exclusions(request.get("exclusions") or [])
    allowed = [f for f in db.foods() if f["id"] not in banned]
    rng = random.Random(seed)
    best, best_r = None, -9.0
    for _ in range(tries):
        tpl = sample_template(rng, allowed, pro * 4 / cal)
        if tpl is None:
            continue
        menu = solve_amounts(tpl, cal, pro, bud)
        if menu is None:
            continue
        r = verify(request, menu)["reward"]
        if r > best_r:
            best, best_r = menu, r
            if r >= good_enough:
                break
    return best


def dumps(menu):
    return json.dumps(menu, ensure_ascii=False, separators=(",", ":"))
