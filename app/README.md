# Hôm Nay Ăn Gì?

Ứng dụng Flutter lên thực đơn cho cả ngày theo mục tiêu calo, protein và ngân sách (VND).
Ứng dụng gọi backend trong `../kitchen/api.py` (`GET /health`, `POST /plan`).

## Chuẩn bị

Chạy backend trên máy tính, lắng nghe mọi địa chỉ để điện thoại trong mạng LAN gọi được:

```bash
cd /data/AI/hom-nay-an-gi
./scripts/serve_all.sh     # mô hình (vLLM) + API trên :8000; in ra địa chỉ LAN để nhập vào app
```

Cài thư viện cho app:

```bash
cd app
flutter pub get
```

## Chạy trên máy ảo Android

```bash
flutter emulators --launch <tên_máy_ảo>
flutter run
```

Địa chỉ máy chủ mặc định là `http://10.0.2.2:8000` (máy ảo dùng địa chỉ này để gọi về máy tính), không cần chỉnh gì thêm.

## Chạy trên điện thoại thật qua mạng LAN

1. Điện thoại và máy tính dùng chung một mạng Wi-Fi.
2. Xem IP LAN của máy tính: `hostname -I` (ví dụ `192.168.1.10`). Mở cổng 8000 trên tường lửa nếu có.
3. Cài sẵn bản release `dist/hom-nay-an-gi.apk` (có trên Drive ở `hom-nay-an-gi/app/`): chép vào điện thoại rồi mở để cài, cho phép "cài ứng dụng không rõ nguồn" nếu được hỏi. Hoặc bật gỡ lỗi USB, cắm điện thoại rồi chạy `flutter run`, hoặc:
   ```bash
   flutter build apk --debug
   adb install build/app/outputs/flutter-apk/app-debug.apk
   ```
4. Trong app, mở **Cài đặt** (biểu tượng bánh răng), nhập `http://192.168.1.10:8000`, bấm **Kiểm tra kết nối**, rồi **Lưu**.

## Chạy trên web

```bash
flutter run -d chrome
```

Địa chỉ máy chủ mặc định trên web là `http://localhost:8000`.

## Kiểm thử

```bash
flutter analyze
flutter test
```

## Cấu trúc

- `lib/models/plan.dart`: các lớp dữ liệu có `fromJson`
- `lib/services/api_client.dart`: gọi API, hết giờ sau 15 giây, thông báo lỗi tiếng Việt
- `lib/services/settings.dart`: lưu địa chỉ máy chủ và cách lên thực đơn bằng `shared_preferences`
- `lib/screens/`: màn hình nhập, kết quả, cài đặt
- `test/`: kiểm thử phân tích JSON (dùng phản hồi thật trong `test/fixtures/`) và kiểm thử form
