import json

import pytest

from kitchen import db, solver
from kitchen.verifier import build_plan, reward, verify

REQ = {"target_calories": 2000, "target_protein": 120, "max_budget": 150000, "exclusions": ["hải sản", "đậu phộng"]}
GOOD = {"breakfast": [{"id": "xoi", "g": 270}, {"id": "hanh_nhan", "g": 20}],
        "lunch": [{"id": "com_gao_lut", "g": 400}, {"id": "thit_bo_xay", "g": 50}, {"id": "sup_lo", "g": 80},
                  {"id": "ca_tim", "g": 110}],
        "dinner": [{"id": "nui_pasta", "g": 140}, {"id": "uc_ga", "g": 230}, {"id": "dau_bap", "g": 100},
                   {"id": "dau_an", "g": 30}],
        "snack": [{"id": "cam", "g": 150}]}


def test_good_menu_gets_top_reward():
    v = verify(REQ, json.dumps(GOOD))
    assert v["stage"] == "ok" and v["reward"] == pytest.approx(0.2, abs=1e-3)
    assert v["within_budget"] and v["diverse"]


@pytest.mark.parametrize("bad", [
    "", "not json", '{"breakfast":[', "[]", '{"breakfast":[]}',
    json.dumps({**GOOD, "extra": []}),
    json.dumps({**GOOD, "lunch": []}),
    json.dumps({**GOOD, "snack": [{"id": "pizza", "g": 100}]}),
    json.dumps({**GOOD, "snack": [{"id": "cam", "g": "150"}]}),
    json.dumps({**GOOD, "snack": [{"id": "cam", "g": 150.5}]}),
    json.dumps({**GOOD, "snack": [{"id": "cam", "g": -5}]}),
    json.dumps({**GOOD, "snack": [{"id": "cam", "g": 100}, {"id": "cam", "g": 50}]}),
    json.dumps({**GOOD, "snack": [{"id": "cam", "g": 150, "note": "x"}]}),
])
def test_invalid_output_is_the_worst_outcome(bad):
    assert verify(REQ, bad)["reward"] == -3.0


def test_code_fence_is_tolerated():
    assert verify(REQ, "```json\n" + json.dumps(GOOD) + "\n```")["stage"] == "ok"


def test_exclusion_beats_everything_but_schema():
    m = json.loads(json.dumps(GOOD))
    m["snack"] = [{"id": "dau_phong", "g": 30}]
    v = verify(REQ, json.dumps(m))
    assert v["stage"] == "safety" and v["reward"] == -2.0 and v["exclusion_hits"] == ["dau_phong"]


def test_over_budget_is_hard_violation():
    v = verify({**REQ, "max_budget": 60000}, json.dumps(GOOD))
    assert v["stage"] == "hard" and -1.5 <= v["reward"] < -1.0 and not v["within_budget"]


def test_hard_penalty_grows_with_the_miss():
    near = verify({**REQ, "target_calories": 2250}, json.dumps(GOOD))["reward"]
    far = verify({**REQ, "target_calories": 3200}, json.dumps(GOOD))["reward"]
    assert -1.5 <= far < near < -1.0


def test_unrealistic_portion_is_hard_violation():
    m = json.loads(json.dumps(GOOD))
    m["dinner"][3]["g"] = 31
    assert verify(REQ, json.dumps(m))["stage"] == "hard"


def test_repeat_loses_diversity_bonus():
    m = json.loads(json.dumps(GOOD))
    m["snack"] = [{"id": "uc_ga", "g": 60}]
    m["dinner"][1]["g"] = 170
    v = verify({**REQ, "target_calories": 1930}, json.dumps(m))
    assert v["stage"] == "ok" and not v["diverse"] and v["reward"] < 0.05


def test_ordering_of_outcomes():
    assert -3.0 < -2.0 < verify({**REQ, "max_budget": 20000}, json.dumps(GOOD))["reward"] < -0.2


def test_deterministic():
    assert all(verify(REQ, json.dumps(GOOD)) == verify(REQ, json.dumps(GOOD)) for _ in range(5))


@pytest.mark.parametrize("term,expect_in,expect_out", [
    ("Hải sản", "tom", "uc_ga"), ("lạc", "bo_dau_phong", "hanh_nhan"), ("sữa", "pho_mai", "sua_dau_nanh"),
    ("seafood", "ca_hoi", "trung_luoc"), ("thịt heo", "gio_lua", "thit_bo_xay"), ("  TRỨNG ", "mi_trung", "dau_phu"),
    ("uc_ga", "uc_ga", "dui_ga"), ("cá hồi", "ca_hoi", "ca_thu"), ("khổ qua", "kho_qua", "bau"),
])
def test_exclusion_resolution(term, expect_in, expect_out):
    banned, unresolved = db.resolve_exclusions([term])
    assert expect_in in banned and expect_out not in banned and not unresolved


def test_unknown_exclusion_is_reported_not_fatal():
    banned, unresolved = db.resolve_exclusions(["sầu riêng"])
    assert not banned and unresolved == ["sầu riêng"]


def test_solver_respects_request():
    for seed in range(5):
        menu = solver.plan(REQ, seed=seed)
        v = verify(REQ, solver.dumps(menu))
        assert v["stage"] == "ok" and v["reward"] > 0.1


def test_build_plan_totals_match_verifier():
    p = build_plan(REQ, json.dumps(GOOD))
    assert p["totals"]["calories"] == 2000 and p["totals"]["cost"] == 79550
    assert sum(i["cost"] for m in p["meals"].values() for i in m) == pytest.approx(79550, abs=12)
    assert reward(REQ, json.dumps(GOOD)) == p["verification"]["reward"]


@pytest.mark.parametrize("term", ["dị ứng tôm", "Không ăn được tôm", "kiêng tôm.", "tránh  tôm"])
def test_exclusion_phrasing(term):
    assert "tom" in db.resolve_exclusions([term])[0]


def test_repeats_are_penalised_even_when_constraints_fail():
    m = json.loads(json.dumps(GOOD))
    m["snack"] = [{"id": "uc_ga", "g": 60}]
    m["breakfast"].append({"id": "sup_lo", "g": 80})
    clean = verify({**REQ, "max_budget": 60000}, json.dumps(GOOD))
    rep = verify({**REQ, "max_budget": 60000}, json.dumps(m))
    assert rep["stage"] == "hard" and rep["repeats"] == 2
    assert rep["reward"] < clean["reward"] - 0.25 and rep["reward"] > -2.0


def test_repeat_penalty_is_capped_and_keeps_ladder_order():
    m = json.loads(json.dumps(GOOD))
    m["snack"] = [{"id": i["id"], "g": i["g"]} for i in GOOD["lunch"]]
    v = verify({**REQ, "max_budget": 20000, "target_calories": 5000}, json.dumps(m))
    assert v["stage"] == "hard" and -2.0 < v["reward"] <= -1.0 - 0.5 - 0.45 + 1e-9


def test_select_best_prefers_budget_over_reward():
    from kitchen.verifier import select_best
    req = {**REQ, "target_calories": 2500}            # GOOD misses calories by 20% -> hard
    rich = json.loads(json.dumps(GOOD))
    rich["dinner"][1] = {"id": "ca_hoi", "g": 220}    # closer on calories but far over budget
    tight = {**req, "max_budget": 90000}
    text, v = select_best(tight, [json.dumps(rich), json.dumps(GOOD), "not json"])
    assert v["within_budget"] and text == json.dumps(GOOD)
