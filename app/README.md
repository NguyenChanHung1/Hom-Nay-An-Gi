# Hôm Nay Ăn Gì? — app

A Flutter app that plans a day of meals from a calorie target, a protein target and a budget in VND. It calls the backend in `../kitchen/api.py` (`GET /health`, `POST /plan`). The app's interface is in Vietnamese.

## Setup

Start the backend on the computer, listening on all addresses so that a phone on the same LAN can reach it. From the repository root:

```bash
./scripts/serve_all.sh     # model (vLLM) + API on :8000; prints the LAN address to enter in the app
```

Install the app's dependencies:

```bash
cd app
flutter pub get
```

## Run on an Android emulator

```bash
flutter emulators --launch <emulator_name>
flutter run
```

The default server address is `http://10.0.2.2:8000`, which is how the emulator reaches the host computer. Nothing else needs to be set.

## Run on a real phone over the LAN

1. Connect the phone and the computer to the same Wi-Fi network.
2. Find the computer's LAN address with `hostname -I` (for example `192.168.1.10`). Open port 8000 in the firewall if there is one.
3. Install the app in one of these ways:
   - Build the release APK with `flutter build apk --release`, copy `build/app/outputs/flutter-apk/app-release.apk` to the phone and open it. Allow "install unknown apps" if asked.
   - Or enable USB debugging, plug the phone in and run `flutter run`.
4. In the app, open **Cài đặt** (Settings, the gear icon), enter `http://192.168.1.10:8000`, tap **Kiểm tra kết nối** (Test connection), then **Lưu** (Save).

## Run on the web

```bash
flutter run -d chrome
```

The default server address on the web is `http://localhost:8000`.

## Tests

```bash
flutter analyze
flutter test
LIVE_API=http://localhost:8000 flutter test test/live_api_test.dart   # contract test against a running backend
```

## Structure

- `lib/models/plan.dart`: data classes with `fromJson`
- `lib/services/api_client.dart`: API calls, a 15-second timeout, error messages in Vietnamese
- `lib/services/settings.dart`: stores the server address and the planning engine with `shared_preferences`
- `lib/screens/`: input, result and settings screens
- `test/`: JSON parsing tests (using real responses in `test/fixtures/`), form tests, and the live API contract test
