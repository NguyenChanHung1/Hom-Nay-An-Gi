# Hôm Nay Ăn Gì?

Trợ lý lập thực đơn một ngày theo mục tiêu calo, protein và ngân sách, tránh thực phẩm dị ứng.
Mô hình: Qwen2.5-Coder-3B-Instruct, fine-tune bằng QLoRA (SFT) rồi GRPO với phần thưởng do
một verifier Python tất định tính.

## Thành phần

| Thư mục | Nội dung |
|---|---|
| `kitchen/` | Food DB đóng băng, verifier + hàm thưởng, bộ giải MILP tham chiếu, prompt, API FastAPI |
| `scripts/` | Dựng DB, sinh dữ liệu, eval, train SFT/GRPO, gộp LoRA, lượng tử AWQ, phục vụ, đo độ trễ |
| `data/processed/` | Dữ liệu đã sinh: `sft` 4170, `val` 150, `grpo` 1200, `test` 200 (20 ca khó/không khả thi) |
| `results/` | Kết quả eval (`*.json`) |
| `app/` | App Flutter (Android + web), xem `app/README.md` |
| `tests/` | Test cho verifier, phân giải món loại trừ, bộ giải |

## Dữ liệu thực phẩm

92 thực phẩm phổ biến ở Việt Nam. Dinh dưỡng trên 100 g lấy từ USDA FoodData Central (SR Legacy,
bản CSV 2018-04). USDA và OpenFoodFacts không có giá, nên giá (VND/100 g, chợ Việt Nam 2026) là
ước lượng thủ công trong `data/foods_curation.csv`. `scripts/build_food_db.py` tạo
`kitchen/data/foods.json` kèm hash sha256; verifier chỉ đọc file này, không gọi mạng.

## Định dạng

Input:
```json
{"target_calories": 2000, "target_protein": 120, "max_budget": 150000, "exclusions": ["hải sản", "dị ứng đậu phộng"]}
```
Mô hình sinh JSON gọn (ít token để nhanh):
```json
{"breakfast":[{"id":"xoi","g":270}],"lunch":[...],"dinner":[...],"snack":[...]}
```
API mở rộng thành output đầy đủ: tên món, gam, calo/protein/fat/carb, chi phí từng món, tổng, và
kết quả kiểm chứng. Tổng luôn được tính lại từ DB, không tin số mô hình tự khai.

## Hàm thưởng (`kitchen/verifier.py`)

| Trường hợp | Thưởng |
|---|---|
| JSON lỗi / sai schema / id không có trong DB | -3.0 (dừng) |
| Có món thuộc `exclusions` | -2.0 (dừng) |
| Vượt ngân sách, lệch calo hoặc protein > 10%, khẩu phần phi thực tế | -1.0 trừ thêm tới 0.5 theo mức vi phạm |
| Đạt mọi ràng buộc | `-(lệch calo + lệch protein)` + 0.2 nếu không lặp nguyên liệu |

Khác SRS gốc ở hai điểm, có chủ ý: JSON lỗi bị phạt nặng nhất (nếu chỉ 0.0 thì mô hình học cách
cố tình sinh JSON hỏng để tránh -1.0); vi phạm cứng có thêm phần phạt theo độ lệch để GRPO còn
tín hiệu phân biệt giữa "suýt đạt" và "sai xa".

## Chạy

```bash
uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python vllm trl peft bitsandbytes datasets scipy fastapi uvicorn pytest
source scripts/env.sh                       # header Python cho Triton, tắt FlashInfer sampler
PYTHONPATH=. .venv/bin/pytest -q tests
PYTHONPATH=. python scripts/gen_data.py     # sinh lại dữ liệu (≈5 phút, 16 tiến trình)
./scripts/run_pipeline.sh                   # baseline few-shot -> SFT -> eval -> GRPO -> eval
```

Phục vụ:
```bash
.venv/bin/python scripts/merge_lora.py --base runs/sft/merged --adapter runs/grpo/adapter --out runs/final/bf16
.venv-quant/bin/python scripts/quantize_awq.py --model runs/final/bf16 --out runs/final/awq
./scripts/serve_model.sh runs/final/awq     # vLLM trên :8080
MODEL_URL=http://127.0.0.1:8080/v1/chat/completions .venv/bin/uvicorn kitchen.api:app --host 0.0.0.0 --port 8000
```
Không có `MODEL_URL` thì API dùng bộ giải MILP. Với `engine=auto`, nếu thực đơn của mô hình
không qua verifier, API tự chuyển sang bộ giải.

## Lưu ý môi trường

- `uv pip install` với các wheel `nvidia-*` CUDA 13 đôi khi làm mất `libnvrtc.so.13`; sửa bằng
  `uv pip install --reinstall --no-deps nvidia-cuda-nvrtc nvidia-cuda-runtime nvidia-cublas ...`.
- `.venv-quant` là venv riêng cho llm-compressor để không đụng môi trường train.
