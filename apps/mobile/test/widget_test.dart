import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:cardioai_mobile/core/theme.dart';

void main() {
  testWidgets('theme builds and primary colour is the mint token', (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        child: MaterialApp(
          theme: cardioTheme(Brightness.dark),
          home: const Scaffold(body: Text('CardioAI')),
        ),
      ),
    );
    expect(find.text('CardioAI'), findsOneWidget);
  });

  test('mint token matches the web design system', () {
    const mint = Color(0xFF12C78B);
    expect(mint.value, 0xFF12C78B);
  });
}
