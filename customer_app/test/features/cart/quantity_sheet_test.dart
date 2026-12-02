import 'package:customer_app/features/cart/presentation/quantity_dialog.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../helpers/widget_harness.dart';

/// The "Enter quantity" sheet: − / + and quick picks only fill the field;
/// Update still validates and returns the same values as typing.
void main() {
  Future<List<int?>> open(
    WidgetTester tester, {
    required int current,
    required int max,
    required int min,
    int? initial,
    Size size = const Size(800, 600),
    double textScale = 1,
  }) async {
    tester.view.physicalSize = size;
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final results = <int?>[];
    await tester.pumpWidget(
      harness(
        Builder(
          builder: (context) => TextButton(
            onPressed: () async => results.add(
              await showQuantityDialog(
                context,
                current: current,
                max: max,
                min: min,
                initial: initial,
              ),
            ),
            child: const Text('open'),
          ),
        ),
        textScaler: TextScaler.linear(textScale),
      ),
    );
    await tester.tap(find.text('open'));
    await tester.pumpAndSettle();
    return results;
  }

  String field(WidgetTester tester) => tester
      .widget<TextField>(find.byKey(const Key('qty-field')))
      .controller!
      .text;

  testWidgets('+ jumps to the minimum, − below it goes to 0', (tester) async {
    final results = await open(tester, current: 0, max: 20, min: 5);
    expect(field(tester), '0');
    await tester.tap(find.byKey(const Key('qty-plus')));
    await tester.pump();
    expect(field(tester), '5');
    await tester.tap(find.byKey(const Key('qty-plus')));
    await tester.pump();
    expect(field(tester), '6');
    await tester.tap(find.byKey(const Key('qty-minus')));
    await tester.pump();
    expect(field(tester), '5');
    await tester.tap(find.byKey(const Key('qty-minus')));
    await tester.pump();
    expect(field(tester), '0');
    await tester.tap(find.byKey(const Key('qty-update')));
    await tester.pumpAndSettle();
    expect(results, [null], reason: 'unchanged returns null');
  });

  testWidgets('quick picks outside min/max are disabled', (tester) async {
    final results = await open(tester, current: 2, max: 8, min: 2);
    expect(find.byKey(const Key('qty-remove')), findsOneWidget);
    await tester.tap(find.byKey(const Key('qty-chip-1')));
    await tester.tap(find.byKey(const Key('qty-chip-10')));
    await tester.pump();
    expect(field(tester), '2', reason: '1 and 10 are not allowed');
    await tester.tap(find.byKey(const Key('qty-chip-5')));
    await tester.pump();
    expect(field(tester), '5');
    await tester.tap(find.byKey(const Key('qty-update')));
    await tester.pumpAndSettle();
    expect(results, [5]);
  });

  testWidgets('Remove returns 0', (tester) async {
    final results = await open(tester, current: 3, max: 8, min: 1);
    await tester.ensureVisible(find.byKey(const Key('qty-remove')));
    await tester.tap(find.byKey(const Key('qty-remove')));
    await tester.pumpAndSettle();
    expect(results, [0]);
  });

  testWidgets('fits at 320 dp with text x2.0', (tester) async {
    await open(
      tester,
      current: 3,
      max: 8,
      min: 2,
      size: const Size(320, 640),
      textScale: 2,
    );
    expect(tester.takeException(), isNull);
    expect(find.byKey(const Key('qty-dialog')), findsOneWidget);
  });
}
