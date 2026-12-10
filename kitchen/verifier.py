"""Deterministic verifier + GRPO reward for "Hôm Nay Ăn Gì?".

Pure standard library, no network, no randomness: the same (request, output) always
gets the same score. Totals are always recomputed from the food DB; nothing the model
claims about calories or cost is trusted.

Reward ladder (worst -> best), so that a broken answer never beats an honest attempt:
  invalid JSON / schema ........ -3.0   (stop)
  excluded food present ........ -2.0   (stop)
  hard constraint violated ..... -1.0 - 0.5 * min(1, total excess) - repeat penalty   in [-1.95, -1.0]
  all constraints satisfied .... -(dev_cal + dev_protein) + 0.2 if no food repeats,
                                 else - repeat penalty                               in [-0.65, 0.2]

repeat penalty = min(0.45, 0.15 * number of repeated foods across the day's meals), applied at
every stage that has a valid menu. With only the +0.2 diversity bonus (granted once every
constraint holds) GRPO collapsed onto one cheap template - rice + tofu + bean sprouts in every
meal for every user - because repeating cost nothing while constraints were still being missed.
"""
import json
import re

from . import db

R_INVALID = -3.0
R_EXCLUDED = -2.0
R_HARD = -1.0
HARD_SHAPING = 0.5
DIVERSITY_BONUS = 0.2
REPEAT_PENALTY = 0.15
REPEAT_PENALTY_CAP = 0.45
TOLERANCE = 0.10
MAX_ITEMS_PER_MEAL = 6
REQUIRED_MEALS = ("breakfast", "lunch", "dinner")

_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.S)


class SchemaError(ValueError):
    pass


def parse_request(req):
    try:
        cal, pro, bud = float(req["target_calories"]), float(req["target_protein"]), float(req["max_budget"])
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"bad request: {e}") from e
    if min(cal, pro, bud) <= 0:
        raise ValueError("bad request: targets and budget must be positive")
    exc = req.get("exclusions") or []
    if not isinstance(exc, list):
        raise ValueError("bad request: exclusions must be a list")
    return cal, pro, bud, [str(x) for x in exc]


def parse_menu(text):
    """Parse the model output into {meal: [(food_id, grams), ...]}. Raises SchemaError."""
    if isinstance(text, str):
        s = text.strip()
        m = _FENCE.match(s)
        if m:
            s = m.group(1)
        try:
            obj = json.loads(s)
        except json.JSONDecodeError as e:
            raise SchemaError(f"invalid JSON: {e.msg}") from e
    else:
        obj = text
    if not isinstance(obj, dict):
        raise SchemaError("top level must be an object")
    if set(obj) != set(db.MEALS):
        raise SchemaError(f"keys must be exactly {list(db.MEALS)}")
    known = db.by_id()
    menu = {}
    for meal in db.MEALS:
        items = obj[meal]
        if not isinstance(items, list):
            raise SchemaError(f"{meal}: must be a list")
        if meal in REQUIRED_MEALS and not items:
            raise SchemaError(f"{meal}: must not be empty")
        if len(items) > MAX_ITEMS_PER_MEAL:
            raise SchemaError(f"{meal}: more than {MAX_ITEMS_PER_MEAL} items")
        seen, out = set(), []
        for it in items:
            if not isinstance(it, dict) or set(it) != {"id", "g"}:
                raise SchemaError(f"{meal}: each item must be {{'id', 'g'}}")
            fid, g = it["id"], it["g"]
            if not isinstance(fid, str) or fid not in known:
                raise SchemaError(f"{meal}: unknown food id {fid!r}")
            if isinstance(g, bool) or not isinstance(g, int) or not 1 <= g <= 2000:
                raise SchemaError(f"{meal}: grams of {fid} must be an integer in 1..2000")
            if fid in seen:
                raise SchemaError(f"{meal}: {fid} listed twice")
            seen.add(fid)
            out.append((fid, g))
        menu[meal] = out
    return menu


def totals(menu):
    known = db.by_id()
    t = {"kcal": 0.0, "protein": 0.0, "fat": 0.0, "carb": 0.0, "cost": 0.0}
    for items in menu.values():
        for fid, g in items:
            f = known[fid]
            for k in ("kcal", "protein", "fat", "carb"):
                t[k] += f[k] * g / 100.0
            t["cost"] += f["price"] * g / 100.0
    return {k: round(v, 2) for k, v in t.items()}


def verify(request, output):
    """Score one candidate. Returns a dict with `reward`, `stage` and all the evidence."""
    cal, pro, bud, exclusions = parse_request(request)
    res = {"stage": "schema", "reward": R_INVALID, "valid_json": False, "violations": []}
    try:
        menu = parse_menu(output)
    except SchemaError as e:
        res["violations"].append(str(e))
        return res
    res["valid_json"] = True
    tot = totals(menu)
    dev_cal = abs(tot["kcal"] - cal) / cal
    dev_pro = abs(tot["protein"] - pro) / pro
    known = db.by_id()
    all_ids = [fid for items in menu.values() for fid, _ in items]
    res.update(
        totals=tot, dev_calories=round(dev_cal, 4), dev_protein=round(dev_pro, 4),
        within_budget=tot["cost"] <= bud, within_calories=dev_cal <= TOLERANCE,
        within_protein=dev_pro <= TOLERANCE, diverse=len(all_ids) == len(set(all_ids)),
        repeats=len(all_ids) - len(set(all_ids)),
    )
    repeat_pen = min(REPEAT_PENALTY_CAP, REPEAT_PENALTY * res["repeats"])

    banned, unresolved = db.resolve_exclusions(exclusions)
    res["unresolved_exclusions"] = unresolved
    hits = sorted(set(all_ids) & banned)
    res["exclusion_hits"] = hits
    if hits:
        res.update(stage="safety", reward=R_EXCLUDED)
        res["violations"].append(f"excluded foods present: {hits}")
        return res

    excess = 0.0
    if not res["within_budget"]:
        excess += tot["cost"] / bud - 1.0
        res["violations"].append(f"cost {tot['cost']:.0f} > budget {bud:.0f}")
    if not res["within_calories"]:
        excess += dev_cal - TOLERANCE
        res["violations"].append(f"calories off by {dev_cal:.1%}")
    if not res["within_protein"]:
        excess += dev_pro - TOLERANCE
        res["violations"].append(f"protein off by {dev_pro:.1%}")
    bad_portions = []
    for items in menu.values():
        for fid, g in items:
            f = known[fid]
            if not f["min_g"] <= g <= f["max_g"]:
                bad_portions.append(fid)
                excess += abs(g - min(max(g, f["min_g"]), f["max_g"])) / f["max_g"]
    res["portions_ok"] = not bad_portions
    if bad_portions:
        res["violations"].append(f"unrealistic portions: {sorted(set(bad_portions))}")
    if res["violations"]:
        res.update(stage="hard", reward=round(R_HARD - HARD_SHAPING * min(1.0, excess) - repeat_pen, 4))
        return res

    reward = -(dev_cal + dev_pro) + (DIVERSITY_BONUS if res["diverse"] else -repeat_pen)
    res.update(stage="ok", reward=round(reward, 4))
    return res


def reward(request, output):
    return verify(request, output)["reward"]


def build_plan(request, output):
    """Expand the compact model output into the full user-facing JSON (names, macros, cost)."""
    menu = parse_menu(output)
    known = db.by_id()
    meals = {}
    for meal, items in menu.items():
        rows = []
        for fid, g in items:
            f = known[fid]
            rows.append({
                "id": fid, "name": f["name_vi"], "grams": g,
                "calories": round(f["kcal"] * g / 100, 1), "protein": round(f["protein"] * g / 100, 1),
                "fat": round(f["fat"] * g / 100, 1), "carb": round(f["carb"] * g / 100, 1),
                "cost": round(f["price"] * g / 100),
            })
        meals[meal] = rows
    t = totals(menu)
    v = verify(request, output)
    return {
        "meals": meals,
        "totals": {"calories": round(t["kcal"]), "protein": round(t["protein"], 1), "fat": round(t["fat"], 1),
                   "carb": round(t["carb"], 1), "cost": round(t["cost"])},
        "verification": {k: v.get(k) for k in ("stage", "reward", "within_budget", "within_calories",
                                               "within_protein", "diverse", "exclusion_hits",
                                               "unresolved_exclusions", "violations")},
    }


def select_best(request, candidates):
    """Pick one of several sampled menus (best-of-N at inference).

    Priority: passes every check > within budget > no excluded food > valid JSON > reward.
    Budget is ranked above the fine-grained reward because staying within budget is the
    guarantee users rely on; reward alone would happily trade a small overspend for accuracy.
    Returns (text, verification).
    """
    scored = []
    for i, text in enumerate(candidates):
        v = verify(request, text)
        key = (v["stage"] == "ok", bool(v.get("within_budget")), v["stage"] not in ("safety", "schema"),
               v["valid_json"], v["reward"], -i)
        scored.append((key, text, v))
    _, text, v = max(scored, key=lambda s: s[0])
    return text, v
