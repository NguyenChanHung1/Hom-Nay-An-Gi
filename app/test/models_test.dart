import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:hom_nay_an_gi/format.dart';
import 'package:hom_nay_an_gi/models/plan.dart';
import 'package:hom_nay_an_gi/services/api_client.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  // Real response captured from POST /plan on the running backend.
  final raw = File('test/fixtures/plan_response.json').readAsStringSync();

  group('PlanResponse.fromJson (real backend payload)', () {
    final plan = PlanResponse.fromJson(jsonDecode(raw) as Map<String, dynamic>);

    test('parses envelope', () {
      expect(plan.engine, 'solver');
      expect(plan.note, isNull);
      expect(plan.latencyMs, greaterThan(0));
      expect(plan.request.targetCalories, 2000);
      expect(plan.request.exclusions, ['hải sản']);
    });

    test('parses all four meals and items', () {
      expect(plan.meals.keys, containsAll(PlanResponse.mealOrder));
      final first = plan.meal('breakfast').first;
      expect(first.id, 'banh_mi');
      expect(first.name, 'Bánh mì trắng');
      expect(first.grams, 160);
      expect(first.calories, 425.6);
      expect(first.cost, 8000);
    });

    test('totals match the sum of items', () {
      final items = plan.meals.values.expand((e) => e);
      final cost = items.fold<double>(0, (a, i) => a + i.cost);
      expect(plan.totals.cost, cost);
      expect(plan.totals.calories, 2000); // int in JSON -> double
      expect(plan.totals.protein, 120.0);
    });

    test('parses verification', () {
      final v = plan.verification;
      expect(v.stage, 'ok');
      expect(v.withinBudget && v.withinCalories && v.withinProtein, isTrue);
      expect(v.exclusionHits, isEmpty);
      expect(v.violations, isEmpty);
      expect(v.allPassed, isTrue);
    });
  });

  test('tolerates empty snack, missing meal, note and violations', () {
    final j = jsonDecode(raw) as Map<String, dynamic>;
    j['meals']['snack'] = [];
    (j['meals'] as Map).remove('dinner');
    j['note'] = 'Không gọi được mô hình, đã dùng bộ giải dự phòng.';
    j['verification']['violations'] = ['Vượt ngân sách'];
    j['verification']['within_budget'] = false;
    final plan = PlanResponse.fromJson(j);
    expect(plan.meal('snack'), isEmpty);
    expect(plan.meal('dinner'), isEmpty);
    expect(plan.note, contains('bộ giải'));
    expect(plan.verification.violations, ['Vượt ngân sách']);
    expect(plan.verification.allPassed, isFalse);
  });

  test('HealthStatus.fromJson', () {
    final h = HealthStatus.fromJson(
      jsonDecode(
        '{"status":"ok","model_configured":false,"foods":92,"db_sha256":"x"}',
      ),
    );
    expect(h.ok, isTrue);
    expect(h.modelConfigured, isFalse);
    expect(h.foods, 92);
  });

  group('error bodies', () {
    test('string detail', () {
      expect(
        parseErrorDetail('{"detail":"Không tìm được thực đơn."}'),
        'Không tìm được thực đơn.',
      );
    });

    test('FastAPI validation list detail (real payload)', () {
      const body =
          '{"detail":[{"type":"greater_than","loc":["body","target_calories"],"msg":"Input should be greater than 500","input":100,"ctx":{"gt":500.0}}]}';
      final msg = parseErrorDetail(body)!;
      expect(msg, contains('Calo mục tiêu'));
      expect(msg, contains('greater than 500'));
    });

    test('non-JSON body', () {
      expect(parseErrorDetail('<html>Bad Gateway</html>'), isNull);
    });

    test('ApiClient maps 422 and network failure to ApiException', () async {
      final api422 = ApiClient(
        baseUrl: () => 'http://x',
        httpClient: MockClient(
          (_) async => http.Response.bytes(
            utf8.encode('{"detail":"Không tìm được thực đơn."}'),
            422,
          ),
        ),
      );
      const req = PlanRequest(
        targetCalories: 2000,
        targetProtein: 120,
        maxBudget: 150000,
      );
      await expectLater(
        api422.plan(req),
        throwsA(
          isA<ApiException>()
              .having((e) => e.message, 'message', 'Không tìm được thực đơn.')
              .having((e) => e.statusCode, 'status', 422),
        ),
      );

      final apiDown = ApiClient(
        baseUrl: () => 'http://x',
        httpClient: MockClient(
          (_) async => throw http.ClientException('refused'),
        ),
      );
      await expectLater(
        apiDown.plan(req),
        throwsA(
          isA<ApiException>().having(
            (e) => e.message,
            'message',
            contains('Không kết nối được'),
          ),
        ),
      );
    });

    test('ApiClient times out with a friendly message', () async {
      final api = ApiClient(
        baseUrl: () => 'http://x',
        timeout: const Duration(milliseconds: 20),
        httpClient: MockClient((_) async {
          await Future<void>.delayed(const Duration(milliseconds: 200));
          return http.Response('{}', 200);
        }),
      );
      await expectLater(
        api.health(),
        throwsA(
          isA<ApiException>().having(
            (e) => e.message,
            'message',
            contains('quá lâu'),
          ),
        ),
      );
    });
  });

  group('format', () {
    test('VND', () {
      expect(formatVnd(120000), '120.000 ₫');
      expect(formatVnd(84590), '84.590 ₫');
      expect(formatVnd(900), '900 ₫');
      expect(formatVnd(5000000), '5.000.000 ₫');
    });
    test('numbers and deviation', () {
      expect(formatNum(14.2), '14,2');
      expect(formatNum(120.0), '120');
      expect(formatDeviation(2000, 2000), '0%');
      expect(formatDeviation(2100, 2000), '+5%');
      expect(formatDeviation(114, 120), '-5%');
    });
    test('parseAmount', () {
      expect(parseAmount('150000'), 150000);
      expect(parseAmount('150.000'), 150000);
      expect(parseAmount('1.500.000 ₫'), 1500000);
      expect(parseAmount('62,5'), 62.5);
      expect(parseAmount(''), isNull);
      expect(parseAmount('abc'), isNull);
    });
  });
}
