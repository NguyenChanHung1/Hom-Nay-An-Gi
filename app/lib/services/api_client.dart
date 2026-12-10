import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/plan.dart';

/// Error with a message that is safe to show to the user (Vietnamese).
class ApiException implements Exception {
  final String message;
  final int? statusCode;
  const ApiException(this.message, {this.statusCode});

  @override
  String toString() => message;
}

const _fieldLabels = {
  'target_calories': 'Calo mục tiêu',
  'target_protein': 'Protein mục tiêu',
  'max_budget': 'Ngân sách',
  'exclusions': 'Món loại trừ',
  'engine': 'Bộ máy',
};

/// Extracts a readable message from an error body. FastAPI returns
/// `{"detail": "..."}` for HTTPException and `{"detail": [{loc, msg, ...}]}`
/// for validation errors.
String? parseErrorDetail(String body) {
  dynamic j;
  try {
    j = jsonDecode(body);
  } catch (_) {
    return null;
  }
  if (j is! Map) return null;
  final d = j['detail'];
  if (d is String) return d.trim().isEmpty ? null : d;
  if (d is List) {
    final parts = <String>[];
    for (final e in d) {
      if (e is Map) {
        final loc = e['loc'];
        final field = loc is List && loc.isNotEmpty ? loc.last.toString() : '';
        final label = _fieldLabels[field] ?? field;
        final msg = (e['msg'] ?? '').toString();
        parts.add(label.isEmpty ? msg : '$label: $msg');
      } else if (e != null) {
        parts.add(e.toString());
      }
    }
    if (parts.isEmpty) return null;
    return 'Dữ liệu không hợp lệ.\n${parts.join('\n')}';
  }
  if (d is Map && d['msg'] != null) return d['msg'].toString();
  return null;
}

class ApiClient {
  static const defaultTimeout = Duration(seconds: 15);

  final String Function() baseUrl;
  final http.Client _http;
  final Duration timeout;

  ApiClient({
    required this.baseUrl,
    http.Client? httpClient,
    this.timeout = defaultTimeout,
  }) : _http = httpClient ?? http.Client();

  Uri _uri(String path, [String? base]) =>
      Uri.parse('${base ?? baseUrl()}$path');

  Future<HealthStatus> health({String? baseUrlOverride}) async {
    final body = await _send(() => _http.get(_uri('/health', baseUrlOverride)));
    return HealthStatus.fromJson(_decodeMap(body));
  }

  Future<PlanResponse> plan(PlanRequest request) async {
    final body = await _send(
      () => _http.post(
        _uri('/plan'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode(request.toJson()),
      ),
    );
    try {
      return PlanResponse.fromJson(_decodeMap(body));
    } on ApiException {
      rethrow;
    } catch (_) {
      throw const ApiException('Máy chủ trả về dữ liệu không đúng định dạng.');
    }
  }

  Map<String, dynamic> _decodeMap(String body) {
    try {
      final j = jsonDecode(body);
      if (j is Map<String, dynamic>) return j;
    } catch (_) {}
    throw const ApiException('Máy chủ trả về dữ liệu không đúng định dạng.');
  }

  Future<String> _send(Future<http.Response> Function() call) async {
    http.Response res;
    try {
      res = await call().timeout(timeout);
    } on TimeoutException {
      throw ApiException(
        'Máy chủ phản hồi quá lâu (quá ${timeout.inSeconds} giây). Vui lòng thử lại.',
      );
    } on FormatException {
      throw const ApiException(
        'Địa chỉ máy chủ không hợp lệ. Hãy kiểm tra lại trong Cài đặt.',
      );
    } on ArgumentError {
      throw const ApiException(
        'Địa chỉ máy chủ không hợp lệ. Hãy kiểm tra lại trong Cài đặt.',
      );
    } catch (_) {
      // SocketException (mobile) / ClientException (web, connection refused...)
      throw const ApiException(
        'Không kết nối được máy chủ. Hãy kiểm tra mạng và địa chỉ máy chủ trong Cài đặt.',
      );
    }
    final body = utf8.decode(res.bodyBytes, allowMalformed: true);
    if (res.statusCode >= 200 && res.statusCode < 300) return body;
    final detail = parseErrorDetail(body);
    final fallback = switch (res.statusCode) {
      422 => 'Yêu cầu không hợp lệ hoặc không tìm được thực đơn phù hợp.',
      502 => 'Máy chủ trả về kết quả không hợp lệ. Vui lòng thử lại.',
      503 => 'Dịch vụ tạm thời không sẵn sàng. Vui lòng thử lại sau.',
      404 => 'Không tìm thấy dịch vụ ở địa chỉ này. Hãy kiểm tra Cài đặt.',
      _ => 'Máy chủ gặp lỗi (mã ${res.statusCode}). Vui lòng thử lại.',
    };
    throw ApiException(detail ?? fallback, statusCode: res.statusCode);
  }
}
