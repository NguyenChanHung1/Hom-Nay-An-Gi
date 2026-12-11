# Hôm Nay Ăn Gì?

Trợ lý lập thực đơn cho một ngày. Người dùng nhập mục tiêu calo, protein, ngân sách và những món không ăn được; hệ thống trả về thực đơn 4 bữa, có gam từng món, dinh dưỡng và chi phí.

- Mô hình: Qwen2.5-Coder-3B-Instruct. Bước 1 fine-tune bằng QLoRA (SFT), bước 2 bằng GRPO, với phần thưởng do một verifier Python tất định tính.
- Khi chạy: bản lượng tử AWQ 4-bit trên vLLM. Mô hình sinh 8 phương án, verifier chọn phương án tốt nhất. Nếu không phương án nào đạt, API chuyển sang bộ giải MILP.
- Giao diện: app Flutter (Android và web).

## Kết quả

Tập test có 200 ca. Trong đó 20 ca rất khó hoặc không khả thi; "ca khả thi" là 180 ca còn lại.

**Các bước huấn luyện.** Đo trên bản bf16, mỗi ca sinh 1 thực đơn, greedy:

| Hệ thống | JSON hợp lệ | Trong ngân sách | Calo ±10% | Protein ±10% | Không món loại trừ | Đạt mọi ràng buộc (ca khả thi) | Không lặp món | Số món khác nhau | Reward TB |
|---|---|---|---|---|---|---|---|---|---|
| Mô hình gốc, zero-shot | 99,0% | 98,5% | 3,0% | 7,5% | 91,5% | 0,6% | 97,5% | 30/92 | -1,45 |
| Mô hình gốc, few-shot | 62,5% | 53,5% | 11,5% | 12,5% | 52,0% | 0,0% | 16,5% | 37/92 | -2,19 |
| SFT (QLoRA) | 100% | 97,5% | 41,5% | 29,0% | 89,5% | 15,6% | 69,0% | 27/92 | -1,09 |
| SFT + GRPO v1 (trước khi sửa reward) | 100% | 100% | 54,5% | 52,0% | 96,5% | 28,9% | **0,0%** | 7/92 | -1,27 |
| SFT + GRPO v2, 300 bước | 100% | 99,5% | 48,0% | 38,0% | 94,0% | 19,4% | 100% | 17/92 | -0,93 |
| **SFT + GRPO v2, 800 bước (bản cuối)** | 100% | 98,5% | 62,5% | 60,5% | 95,0% | **38,9%** | 99,5% | 31/92 | **-0,69** |
| Bộ giải MILP (mức trần tham chiếu) | 99,5% | 99,5% | 92,5% | 93,5% | 99,5% | 98,3% | 99,5% | 90/92 | 0,06 |

**Bản triển khai.** AWQ 4-bit trên vLLM, gửi từng yêu cầu một, đủ 200 ca kể cả 20 ca khó. Độ trễ tính cả thời gian verifier chọn phương án:

| Cách sinh | Đạt mọi ràng buộc | Trong ngân sách | p50 | p95 | Tối đa | Dưới 2 s |
|---|---|---|---|---|---|---|
| Greedy, 1 phương án | 32,0% | 97,5% | 1,48 s | 1,57 s | 1,62 s | 100% |
| Best-of-4 | 51,0% | 97,5% | 1,61 s | 1,68 s | 1,74 s | 100% |
| **Best-of-8 (mặc định)** | **68,0%** | **98,0%** | 1,68 s | 1,76 s | 1,80 s | **100%** |

Ở chế độ `auto`, bộ giải MILP chạy song song với mô hình. Nếu cả 8 phương án đều trượt verifier, API trả thực đơn của bộ giải, nên người dùng không phải chờ thêm (dưới 2 s trong các lần thử). Mỗi phản hồi có trường `engine` cho biết thực đơn do mô hình hay bộ giải lập. Bảng đầy đủ nằm ở `results/REPORT.md`, tạo bằng `python scripts/report.py`.

**Đối chiếu với yêu cầu phi chức năng của SRS:**

| Yêu cầu | Kết quả |
|---|---|
| Độ trễ dưới 2 s sau khi lượng tử 4-bit | Best-of-8: p50 1,68 s, tối đa 1,80 s; 100% ca dưới 2 s (RTX 4060 Ti 16 GB) |
| Trên 95% thực đơn trong ngân sách sau GRPO | 98,0% với best-of-8 (98,5% ở bản bf16) |
| Verifier độc lập, tất định | `kitchen/verifier.py` chỉ đọc `foods.json` (có hash sha256), không gọi mạng, không dùng số ngẫu nhiên; có test riêng |

**Đã thử những gì và rút ra gì:**

- Few-shot kém hơn zero-shot. Mô hình chép lại ví dụ (cùng bộ món, 100 g mỗi món) và bịa id không có trong DB.
- SFT dạy được định dạng (100% JSON hợp lệ) nhưng chưa canh đúng số lượng.
- GRPO v1 bị reward hacking. Mô hình thu về một khuôn 7 món dùng cho mọi yêu cầu, và không thực đơn nào còn đạt tiêu chí không lặp món. Cách sửa là thêm phạt lặp món ở mọi tầng của reward; khi đó v2 giữ được sự đa dạng.
- GRPO v2 chạy tiếp từ 300 lên 800 bước vì reward vẫn đang tăng. Tỉ lệ đạt mọi ràng buộc tăng gấp đôi, số món dùng tăng từ 17 lên 31.
- Best-of-N kèm verifier là cách tăng chất lượng rẻ nhất lúc chạy. vLLM sinh 8 phương án gần như cùng lúc nên chỉ chậm thêm khoảng 0,2 s. Verifier chọn theo thứ tự: đạt mọi ràng buộc, rồi trong ngân sách, rồi đến reward.

## Thành phần

| Thư mục | Nội dung |
|---|---|
| `kitchen/` | Food DB đóng băng, verifier và hàm thưởng, bộ giải MILP tham chiếu, prompt, API FastAPI |
| `scripts/` | Dựng DB, sinh dữ liệu, eval, train SFT/GRPO, gộp LoRA, lượng tử AWQ, phục vụ, đo độ trễ, lưu trữ model |
| `data/processed/` | Dữ liệu đã sinh: `sft` 4170, `val` 150, `grpo` 1200, `test` 200 (có 20 ca khó hoặc không khả thi) |
| `results/` | Kết quả eval (`*.json`) và `REPORT.md` |
| `app/` | App Flutter (Android và web), xem `app/README.md` |
| `tests/` | Test cho verifier, phân giải món loại trừ, bộ giải |

## Dữ liệu thực phẩm

DB gồm 92 thực phẩm phổ biến ở Việt Nam.

- Dinh dưỡng trên 100 g lấy từ USDA FoodData Central (SR Legacy, bản CSV 2018-04).
- USDA và OpenFoodFacts không có giá, nên giá (VND/100 g, chợ Việt Nam 2026) là ước lượng thủ công, nằm trong `data/foods_curation.csv`.
- `scripts/build_food_db.py` tạo `kitchen/data/foods.json` kèm hash sha256. Verifier chỉ đọc file này, không gọi mạng.

Món loại trừ được nhận ở dạng câu tự nhiên, ví dụ "dị ứng hải sản", "không ăn được lạc" hay "kiêng thịt bò". Câu được chuẩn hóa rồi ánh xạ sang tag (seafood, peanut, beef…). Cụm nào không hiểu được trả về trong `unresolved_exclusions`, không bị bỏ qua.

## Định dạng

Input:
```json
{"target_calories": 2000, "target_protein": 120, "max_budget": 150000, "exclusions": ["hải sản", "dị ứng đậu phộng"]}
```

Mô hình sinh JSON gọn, ít token để nhanh:
```json
{"breakfast":[{"id":"xoi","g":270}],"lunch":[...],"dinner":[...],"snack":[...]}
```

API mở rộng thành output đầy đủ: tên món, gam, calo/protein/fat/carb và chi phí từng món, tổng cả ngày, cùng kết quả kiểm chứng. Tổng luôn được tính lại từ DB, không dùng số mô hình tự khai.

## Hàm thưởng (`kitchen/verifier.py`)

| Trường hợp | Thưởng |
|---|---|
| JSON lỗi, sai schema hoặc id không có trong DB | -3,0 (dừng chấm) |
| Có món thuộc `exclusions` | -2,0 (dừng chấm) |
| Vượt ngân sách, lệch calo hoặc protein quá 10%, khẩu phần phi thực tế | -1,0, trừ thêm tới 0,5 theo mức vi phạm |
| Đạt mọi ràng buộc | `-(lệch calo + lệch protein)`, cộng 0,2 nếu không lặp món giữa các bữa |
| Lặp món giữa các bữa (áp dụng ở mọi tầng) | trừ 0,15 mỗi lần lặp, tối đa 0,45 |

Có ba điểm khác SRS gốc, đều có chủ ý:

1. JSON lỗi bị phạt nặng nhất. Nếu chỉ cho 0,0, mô hình sẽ học cách cố tình sinh JSON hỏng để tránh mức -1,0.
2. Vi phạm ràng buộc cứng bị phạt thêm theo độ lệch, để GRPO phân biệt được "suýt đạt" với "sai xa".
3. Có phạt lặp món, để chống kiểu reward hacking đã gặp ở GRPO v1.

## Chạy

Cài đặt và huấn luyện:
```bash
uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python vllm trl peft bitsandbytes datasets scipy fastapi uvicorn pytest
source scripts/env.sh                       # header Python cho Triton, tắt FlashInfer sampler
PYTHONPATH=. .venv/bin/pytest -q tests
PYTHONPATH=. python scripts/gen_data.py     # sinh lại dữ liệu (khoảng 5 phút, 16 tiến trình)
./scripts/run_pipeline.sh                   # baseline few-shot -> SFT -> eval -> GRPO -> eval
STEPS=800 ./scripts/continue_grpo.sh        # chạy tiếp GRPO tới 800 bước, rồi eval
./scripts/finalize.sh grpo_long             # gộp LoRA, lượng tử AWQ, đo độ trễ
```

Phục vụ cho app:
```bash
./scripts/serve_all.sh        # vLLM (runs/final/awq) trên :8080 và API trên :8000, chạy nền
./scripts/serve_all.sh stop
```
- `MODEL_CANDIDATES` đặt số phương án mô hình sinh, mặc định 8.
- Nếu không đặt `MODEL_URL`, API chỉ dùng bộ giải MILP.

Model đã train được lưu trên Google Drive, ở `hom-nay-an-gi/models/` (qua rclone remote `gdrive:`, bằng `scripts/archive_models.sh`). Trên máy chỉ giữ bản AWQ cuối và các adapter LoRA. Lấy lại một model:
```bash
rclone copy gdrive:hom-nay-an-gi/models/grpo_v2_800_bf16 runs/final/bf16
```

## App

App nằm trong `app/`. Bản APK release ở `dist/hom-nay-an-gi.apk`, đồng thời có trên Drive ở `hom-nay-an-gi/app/`. Cách cài và cấu hình địa chỉ máy chủ xem `app/README.md`.

Đã kiểm tra:
- 16 test widget và model.
- Một test hợp đồng gọi API thật: `LIVE_API=http://localhost:8000 flutter test test/live_api_test.dart`.
- Chạy bản web trên Chrome qua luồng nhập, thực đơn, và lỗi khi yêu cầu không khả thi.

## Lưu ý môi trường

- `uv pip install` với các wheel `nvidia-*` CUDA 13 đôi khi làm mất `libnvrtc.so.13`. Sửa bằng `uv pip install --reinstall --no-deps nvidia-cuda-nvrtc nvidia-cuda-runtime nvidia-cublas ...`.
- `.venv-quant` là venv riêng cho llm-compressor, để không đụng môi trường train.
- Job dài nên chạy bằng `setsid nohup ... &`, vì tiến trình nền sẽ chết theo phiên terminal. Riêng GRPO tự chạy tiếp từ checkpoint mới nhất.
