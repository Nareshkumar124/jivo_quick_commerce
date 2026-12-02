import 'package:customer_app/app/app_shell.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  for (final width in [320.0, 360.0]) {
    for (final scale in [1.3, 2.0]) {
      testWidgets('tab bar fits at $width dp, text x$scale', (tester) async {
        tester.view.physicalSize = Size(width * 3, 800 * 3);
        tester.view.devicePixelRatio = 3;
        addTearDown(tester.view.reset);
        var tapped = -1;
        await tester.pumpWidget(
          MaterialApp(
            home: MediaQuery(
              data: MediaQueryData(
                size: Size(width, 800),
                textScaler: TextScaler.linear(scale),
                padding: const EdgeInsets.only(bottom: 24),
              ),
              child: Scaffold(
                bottomNavigationBar: CustomerTabBar(
                  selectedIndex: 0,
                  onSelected: (i) => tapped = i,
                  items: const [
                    CustomerTabItem(
                      icon: Icons.home_outlined,
                      selectedIcon: Icons.home_rounded,
                      label: 'Home',
                    ),
                    CustomerTabItem(
                      icon: Icons.person_outline_rounded,
                      selectedIcon: Icons.person_rounded,
                      label: 'Account',
                    ),
                  ],
                ),
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
        expect(find.byIcon(Icons.home_rounded), findsOneWidget);
        expect(find.byIcon(Icons.person_outline_rounded), findsOneWidget);
        final account = find.bySemanticsLabel('Account');
        expect(tester.getSize(account).height, greaterThanOrEqualTo(48));
        await tester.tap(find.text('Account'));
        expect(tapped, 1);
        final semantics = tester.getSemantics(find.bySemanticsLabel('Home'));
        expect(semantics, isSemantics(isSelected: true, isButton: true));
      });
    }
  }
}
