import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hom_nay_an_gi/main.dart';
import 'package:hom_nay_an_gi/services/api_client.dart';
import 'package:hom_nay_an_gi/services/settings.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  final fixture = File('test/fixtures/plan_response.json').readAsBytesSync();

  Future<List<http.Request>> pumpApp(WidgetTester tester) async {
    tester.view.physicalSize = const Size(1080, 4000);
    tester.view.devicePixelRatio = 2.0;
    addTearDown(tester.view.reset);
    SharedPreferences.setMockInitialValues({});
    final settings = AppSettings();
    await settings.load();
    final calls = <http.Request>[];
    final api = ApiClient(
      baseUrl: () => settings.baseUrl,
      httpClient: MockClient((req) async {
        calls.add(req);
        return http.Response.bytes(
          fixture,
          200,
          headers: {'content-type': 'application/json'},
        );
      }),
    );
    await tester.pumpWidget(HomNayAnGiApp(settings: settings, api: api));
    return calls;
  }

  testWidgets('form shows defaults and blocks invalid input', (tester) async {
    final calls = await pumpApp(tester);

    expect(find.widgetWithText(TextFormField, '2000'), findsOneWidget);
    expect(find.widgetWithText(TextFormField, '120'), findsOneWidget);
    expect(find.widgetWithText(TextFormField, '150000'), findsOneWidget);

    await tester.enterText(find.byKey(const Key('calories')), '100');
    await tester.enterText(find.byKey(const Key('protein')), '');
    await tester.enterText(find.byKey(const Key('budget')), '5000');
    await tester.tap(find.byKey(const Key('submit')));
    await tester.pumpAndSettle();

    expect(
      find.text('Calo phải lớn hơn 500 và không quá 6.000'),
      findsOneWidget,
    );
    expect(find.text('Vui lòng nhập lượng protein'), findsOneWidget);
    expect(
      find.text('Ngân sách phải lớn hơn 10.000 ₫ và không quá 5.000.000 ₫'),
      findsOneWidget,
    );
    expect(calls, isEmpty, reason: 'invalid form must not hit the network');
  });

  testWidgets('valid form posts request and shows the menu', (tester) async {
    final calls = await pumpApp(tester);

    await tester.tap(find.widgetWithText(FilterChip, 'hải sản'));
    await tester.enterText(find.byKey(const Key('customExclusion')), 'rau mùi');
    await tester.tap(find.byKey(const Key('submit')));
    await tester.pumpAndSettle();

    expect(calls, hasLength(1));
    expect(calls.single.url.toString(), 'http://10.0.2.2:8000/plan');
    final body = jsonDecode(calls.single.body) as Map<String, dynamic>;
    expect(body['target_calories'], 2000);
    expect(body['max_budget'], 150000);
    expect(body['exclusions'], ['hải sản', 'rau mùi']);
    expect(body['engine'], 'auto');

    expect(find.text('Thực đơn hôm nay'), findsOneWidget);
    for (final label in ['Sáng', 'Trưa', 'Tối', 'Phụ']) {
      expect(find.text(label), findsOneWidget);
    }
    expect(find.text('Bánh mì trắng'), findsOneWidget);
    expect(find.text('Trong ngân sách'), findsOneWidget);
    expect(find.text('84.590 ₫ / 150.000 ₫'), findsOneWidget);

    await tester.tap(find.byKey(const Key('regenerate')));
    await tester.pumpAndSettle();
    expect(calls, hasLength(2));
  });
}
