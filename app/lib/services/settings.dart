import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Persisted app settings: backend base URL and engine choice.
class AppSettings extends ChangeNotifier {
  static const _kBaseUrl = 'base_url';
  static const _kEngine = 'engine';
  static const engines = ['auto', 'model', 'solver'];

  /// Android emulator reaches the host PC via 10.0.2.2.
  static String get defaultBaseUrl =>
      kIsWeb ? 'http://localhost:8000' : 'http://10.0.2.2:8000';

  String _baseUrl = defaultBaseUrl;
  String _engine = 'auto';

  String get baseUrl => _baseUrl;
  String get engine => _engine;

  static String normalizeUrl(String raw) {
    var s = raw.trim();
    if (s.isEmpty) return defaultBaseUrl;
    if (!s.contains('://')) s = 'http://$s';
    while (s.endsWith('/')) {
      s = s.substring(0, s.length - 1);
    }
    return s;
  }

  static bool isValidUrl(String raw) {
    final u = Uri.tryParse(normalizeUrl(raw));
    return u != null &&
        (u.scheme == 'http' || u.scheme == 'https') &&
        u.host.isNotEmpty;
  }

  Future<void> load() async {
    try {
      final p = await SharedPreferences.getInstance();
      _baseUrl = normalizeUrl(p.getString(_kBaseUrl) ?? defaultBaseUrl);
      final e = p.getString(_kEngine);
      _engine = engines.contains(e) ? e! : 'auto';
    } catch (_) {
      // Keep defaults if storage is unavailable.
    }
    notifyListeners();
  }

  Future<void> save({required String baseUrl, required String engine}) async {
    _baseUrl = normalizeUrl(baseUrl);
    _engine = engines.contains(engine) ? engine : 'auto';
    notifyListeners();
    final p = await SharedPreferences.getInstance();
    await p.setString(_kBaseUrl, _baseUrl);
    await p.setString(_kEngine, _engine);
  }
}
