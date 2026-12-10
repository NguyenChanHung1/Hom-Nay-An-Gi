"""Prompt format shared by data generation, training, evaluation and serving."""
import json

from . import db


def food_table():
    rows = ["id kcal protein(g) gia(nghin dong) | tren 100g"]
    for f in db.foods():
        rows.append(f"{f['id']} {f['kcal']:g} {f['protein']:g} {f['price'] / 1000:g}")
    return "\n".join(rows)


SYSTEM = (
    "Bạn là trợ lý lập thực đơn một ngày. Nhận yêu cầu JSON gồm target_calories (kcal), "
    "target_protein (g), max_budget (VND) và exclusions (thực phẩm cần tránh). "
    "Chỉ trả về một JSON thu gọn đúng dạng "
    '{"breakfast":[{"id":"...","g":0}],"lunch":[...],"dinner":[...],"snack":[...]} '
    "với id lấy từ bảng thực phẩm và g là số gam (số nguyên). Tổng calo và protein phải lệch "
    "không quá 10% so với mục tiêu, tổng chi phí không vượt max_budget, không dùng thực phẩm "
    "bị loại trừ, không lặp lại thực phẩm giữa các bữa.\n\nBảng thực phẩm:\n"
)


def system_prompt(with_table=True):
    """with_table=False is the short prompt used by the fine-tuned model, which has learned the
    food ids and their values in SFT; the base model needs the table to know the ids at all."""
    return SYSTEM + food_table() if with_table else SYSTEM.rsplit("\n\n", 1)[0]


def user_prompt(request):
    keep = {k: request[k] for k in ("target_calories", "target_protein", "max_budget", "exclusions")}
    return json.dumps(keep, ensure_ascii=False, separators=(",", ":"))


def messages(request, answer=None, with_table=True):
    m = [{"role": "system", "content": system_prompt(with_table)}, {"role": "user", "content": user_prompt(request)}]
    if answer is not None:
        m.append({"role": "assistant", "content": answer})
    return m
