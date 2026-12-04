import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:resto_dbesto_mobile/core/constants.dart';
import 'package:resto_dbesto_mobile/main.dart';
import 'package:resto_dbesto_mobile/providers/auth_provider.dart';

void main() {
  setUp(() async {
    SharedPreferences.setMockInitialValues(<String, Object>{});
    await Constants.initBaseUrl();
  });

  testWidgets('Menampilkan halaman login saat belum terautentikasi',
      (WidgetTester tester) async {
    await tester.pumpWidget(
      MultiProvider(
        providers: [
          ChangeNotifierProvider<AuthProvider>(
            create: (_) => AuthProvider(),
          ),
        ],
        child: const RestoDBestoApp(),
      ),
    );

    await tester.pump();
    await tester.pump(const Duration(milliseconds: 200));

    expect(find.byType(MaterialApp), findsOneWidget);

    final textFields = find.byType(TextField);
    final textFormFields = find.byType(TextFormField);
    expect(
      textFields.evaluate().isNotEmpty || textFormFields.evaluate().isNotEmpty,
      isTrue,
    );
  });
}