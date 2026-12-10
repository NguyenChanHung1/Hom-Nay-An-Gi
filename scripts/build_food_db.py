"""Build the frozen food database (kitchen/data/foods.json) from the USDA SR Legacy snapshot.

Nutrition comes from USDA FoodData Central (SR Legacy, 2018-04 CSV release).
Prices are NOT in USDA: they are hand-curated Vietnamese market estimates (VND per 100 g
of the food as eaten) in data/foods_curation.csv.

Run once; the verifier only ever reads the resulting JSON, so it never touches the network.
"""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USDA = ROOT / "data/usda/FoodData_Central_sr_legacy_food_csv_2018-04"
NUTRIENTS = {"1008": "kcal", "1003": "protein", "1004": "fat", "1005": "carb"}
SLOTS = {"B": "breakfast", "L": "lunch", "D": "dinner", "S": "snack"}

# Free-text exclusion terms (as users type them) -> tags or food ids. Keys are normalised
# (lowercase, single spaces). Anything not found here falls back to matching tags / names.
ALIASES = {
    "hải sản": ["seafood"], "hai san": ["seafood"], "đồ biển": ["seafood"],
    "cá": ["fish"], "ca": ["fish"], "tôm": ["shrimp"], "tom": ["shrimp"], "cua": ["crab"], "mực": ["squid"],
    "động vật có vỏ": ["shellfish"], "giáp xác": ["crustacean"], "tôm cua": ["crustacean"],
    "cá hồi": ["salmon"], "cá ngừ": ["tuna"], "cá thu": ["mackerel"], "đồ hộp": ["canned"],
    "đậu phộng": ["peanut"], "dau phong": ["peanut"], "lạc": ["peanut"], "đậu phụng": ["peanut"],
    "các loại hạt": ["tree_nut", "peanut"], "hạt": ["tree_nut", "peanut"], "nuts": ["tree_nut", "peanut"],
    "hạt cây": ["tree_nut"], "tree nuts": ["tree_nut"], "hạnh nhân": ["almond"], "hạt điều": ["cashew"],
    "óc chó": ["walnut"], "mè": ["sesame"], "vừng": ["sesame"],
    "sữa": ["dairy"], "sua": ["dairy"], "sữa bò": ["dairy"], "bơ sữa": ["dairy"], "chế phẩm từ sữa": ["dairy"],
    "lactose": ["lactose"], "đường lactose": ["lactose"], "phô mai": ["cheese"], "sữa chua": ["yogurt"],
    "trứng": ["egg"], "trung": ["egg"], "eggs": ["egg"],
    "đậu nành": ["soy"], "dau nanh": ["soy"], "đậu tương": ["soy"], "soya": ["soy"], "đậu phụ": ["tofu"],
    "đậu hũ": ["tofu"], "tàu hũ": ["tofu"],
    "gluten": ["gluten"], "lúa mì": ["wheat"], "bột mì": ["wheat"], "bánh mì": ["bread"],
    "thịt": ["meat"], "thit": ["meat"], "thịt đỏ": ["red_meat"], "thịt lợn": ["pork"], "thịt heo": ["pork"],
    "heo": ["pork"], "lợn": ["pork"], "thịt bò": ["beef"], "bò": ["beef"], "thịt gà": ["chicken"],
    "gà": ["chicken"], "ga": ["chicken"], "vịt": ["duck"], "thịt vịt": ["duck"], "gia cầm": ["poultry"],
    "thịt chế biến sẵn": ["processed_meat"], "giò chả": ["processed_meat"], "giò lụa": ["processed_meat"],
    "nấm": ["mushroom"], "khổ qua": ["bitter_melon"], "mướp đắng": ["bitter_melon"], "cà tím": ["eggplant"],
    "đậu bắp": ["okra"], "cà chua": ["tomato"], "cà rốt": ["carrot"], "bắp cải": ["cabbage"],
    "rau cải": ["cruciferous"], "họ cải": ["cruciferous"], "bông cải": ["broccoli", "cauliflower"],
    "súp lơ": ["broccoli", "cauliflower"], "rau bina": ["spinach"], "cải bó xôi": ["spinach"],
    "giá": ["bean_sprout"], "giá đỗ": ["bean_sprout"], "dưa leo": ["cucumber"], "dưa chuột": ["cucumber"],
    "bí đỏ": ["pumpkin"], "bí ngô": ["pumpkin"],
    "chuối": ["banana"], "xoài": ["mango"], "dứa": ["pineapple"], "thơm": ["pineapple"], "khóm": ["pineapple"],
    "đu đủ": ["papaya"], "ổi": ["guava"], "nho": ["grape"], "táo": ["apple"], "cam": ["orange"],
    "trái bơ": ["avocado"], "quả bơ": ["avocado"], "dưa hấu": ["watermelon"], "dừa": ["coconut"],
    "họ cam quýt": ["citrus"], "trái cây": ["fruit"], "hoa quả": ["fruit"],
    "đồ ngọt": ["sweet"], "bánh kẹo": ["sweet"], "đường": ["sweet"], "sô cô la": ["chocolate"],
    "socola": ["chocolate"], "mật ong": ["honey"], "kem": ["ice_cream"],
    "cơm": ["rice"], "gạo": ["rice"], "xôi": ["sticky_rice"], "nếp": ["sticky_rice"], "bún": ["bun_pho"],
    "phở": ["bun_pho"], "mì": ["noodle"], "khoai": ["tuber"], "khoai lang": ["sweet_potato"],
    "khoai tây": ["potato"], "khoai môn": ["taro"], "ngô": ["corn"], "bắp": ["corn"], "yến mạch": ["oat"],
    "tinh bột": ["grain", "tuber"], "đậu": ["legume"], "các loại đậu": ["legume"], "đậu xanh": ["mung_bean"],
    "dầu ô liu": ["olive_oil"], "bơ": ["butter", "avocado"], "bơ lạt": ["butter"], "họ cà": ["nightshade"],
}


def main():
    wanted = {}
    with open(ROOT / "data/foods_curation.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        wanted[r["fdc_id"]] = r
    desc = {}
    with open(USDA / "food.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["fdc_id"] in wanted:
                desc[r["fdc_id"]] = r["description"]
    nut = {k: {} for k in wanted}
    with open(USDA / "food_nutrient.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["fdc_id"] in wanted and r["nutrient_id"] in NUTRIENTS:
                nut[r["fdc_id"]][NUTRIENTS[r["nutrient_id"]]] = float(r["amount"])

    foods = []
    for r in rows:
        n = nut[r["fdc_id"]]
        missing = [k for k in NUTRIENTS.values() if k not in n]
        if r["fdc_id"] not in desc or missing:
            raise SystemExit(f"{r['id']}: fdc {r['fdc_id']} missing {missing or 'food row'}")
        foods.append({
            "id": r["id"], "name_vi": r["name_vi"], "usda_fdc_id": int(r["fdc_id"]),
            "usda_description": desc[r["fdc_id"]],
            "kcal": round(n["kcal"], 1), "protein": round(n["protein"], 2),
            "fat": round(n["fat"], 2), "carb": round(n["carb"], 2),
            "price": int(r["price_vnd_100g"]), "category": r["category"],
            "slots": [SLOTS[c] for c in r["slots"]],
            "min_g": int(r["min_g"]), "max_g": int(r["max_g"]), "tags": r["tags"].split("|"),
        })
    ids = [f["id"] for f in foods]
    assert len(ids) == len(set(ids)), "duplicate ids"
    all_tags = {t for f in foods for t in f["tags"]} | set(ids)
    for k, v in ALIASES.items():
        bad = [t for t in v if t not in all_tags]
        assert not bad, f"alias {k!r} -> unknown {bad}"

    body = {
        "source": "USDA FoodData Central SR Legacy 2018-04 (per 100 g); prices: curated VND/100 g, Vietnam 2026",
        "units": {"nutrients": "per 100 g", "price": "VND per 100 g"},
        "foods": foods, "exclusion_aliases": ALIASES,
    }
    canon = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    body["sha256"] = hashlib.sha256(canon.encode()).hexdigest()
    out = ROOT / "kitchen/data/foods.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(body, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(foods)} foods -> {out}  sha256={body['sha256'][:12]}")


if __name__ == "__main__":
    main()
