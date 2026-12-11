// Contract test against a running backend (skipped unless LIVE_API is set):
//   LIVE_API=http://localhost:8000 flutter test test/live_api_test.dart
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:hom_nay_an_gi/models/plan.dart';
import 'package:hom_nay_an_gi/services/api_client.dart';

void main() {
  final base = Platform.environment['LIVE_API'];
  final skip = base == null ? 'set LIVE_API to run against a live backend' : null;
  final api = ApiClient(baseUrl: () => base ?? '');

  test('health', () async {
    final h = await api.health();
    expect(h.foods, 92);
  }, skip: skip);

  for (final engine in ['auto', 'model', 'solver']) {
    test('plan via $engine parses the real response', () async {
      final p = await api.plan(PlanRequest(
        targetCalories: 2000, targetProtein: 110, maxBudget: 150000,
        exclusions: const ['dị ứng hải sản', 'không ăn được lạc'], engine: engine));
      expect(PlanResponse.mealOrder.every((m) => p.meal(m).isNotEmpty), isTrue);
      expect(p.totals.calories, greaterThan(0));
      expect(p.engine, engine == 'auto' ? anyOf('model', 'solver') : engine);
      expect(p.verification.exclusionHits, isEmpty);
      expect(p.latencyMs, lessThan(2000));
      for (final m in PlanResponse.mealOrder) {
        for (final it in p.meal(m)) {
          expect(it.name, isNotEmpty);
          expect(it.grams, greaterThan(0));
        }
      }
    }, skip: skip);
  }

  test('infeasible request shows the server message', () async {
    await expectLater(
      api.plan(const PlanRequest(targetCalories: 1800, targetProtein: 90, maxBudget: 30000)),
      throwsA(isA<ApiException>()
          .having((e) => e.statusCode, 'status', 422)
          .having((e) => e.message, 'message', contains('ngân sách'))));
  }, skip: skip);
}
