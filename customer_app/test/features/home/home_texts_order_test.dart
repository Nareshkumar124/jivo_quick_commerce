import 'package:customer_app/app/bootstrap.dart';
import 'package:customer_app/features/catalog/data/fake_catalog_repository.dart';
import 'package:customer_app/features/catalog/presentation/all_products_screen.dart';
import 'package:customer_app/features/catalog/presentation/catalog_controllers.dart';
import 'package:customer_app/features/home/presentation/home_all_products.dart';
import 'package:customer_app/features/home/presentation/home_screen.dart';
import 'package:customer_app/features/launch/data/config_repository.dart';
import 'package:customer_app/features/launch/domain/launch_config.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../helpers/test_app.dart';

/// Home texts from `config/app` (`home`) and the products-first order
/// (2026-12-02).

void _tall(WidgetTester tester) {
  tester.view.physicalSize = const Size(800, 9000);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
}

LaunchConfig _withHome(HomeCopy home) {
  final s = FakeConfigRepository.sample;
  return LaunchConfig(
    maintenance: s.maintenance,
    termsVersion: s.termsVersion,
    policies: s.policies,
    minSupportedVersion: s.minSupportedVersion,
    latestVersion: s.latestVersion,
    supportPhone: s.supportPhone,
    supportEmail: s.supportEmail,
    home: home,
  );
}

/// Whether [text] shows anywhere, also inside a [Text.rich].
Finder _anyText(String text) => find.byWidgetPredicate(
  (w) =>
      (w is Text && (w.data ?? w.textSpan?.toPlainText() ?? '') == text) ||
      (w is RichText && w.text.toPlainText() == text),
);

void main() {
  setUpAll(initializeFormatting);

  testWidgets('without config texts Home uses its own texts', (tester) async {
    _tall(tester);
    await TestApp(tokens: signedInTokens).pump(tester);
    expect(
      find.textContaining('Pure water at your door', findRichText: true),
      findsOneWidget,
    );
    expect(find.text('Search water'), findsOneWidget);
    expect(find.text('All products'), findsOneWidget);
    expect(find.text('YOUR USUAL'), findsOneWidget);
    expect(find.text('REFER A FRIEND'), findsOneWidget);
    expect(find.text('Invite now'), findsOneWidget);
    expect(find.text('Live order tracking'), findsOneWidget);
    expect(find.text('Cash on delivery'), findsOneWidget);
    expect(find.textContaining('-min delivery'), findsOneWidget);
  });

  testWidgets('config texts replace the app texts', (tester) async {
    _tall(tester);
    final app = TestApp(tokens: signedInTokens);
    app.config.config = _withHome(
      const HomeCopy(
        headline: 'Fresh oil at home',
        searchHint: 'Search oils',
        referEyebrow: 'Share Jivo',
        referTitle: 'Get a free bottle',
        referSubtitle: 'After their first delivery',
        referButton: 'Share now',
        yourUsualLabel: 'Buy again',
        allProductsTitle: 'Our range',
        trustDelivery: 'Fast delivery',
        trustTracking: 'Track live',
        trustCod: 'Pay on delivery',
      ),
    );
    await app.pump(tester);

    expect(
      find.textContaining('Fresh oil at home', findRichText: true),
      findsOneWidget,
    );
    expect(
      find.textContaining('Pure water at your door', findRichText: true),
      findsNothing,
    );
    expect(find.text('Search oils'), findsOneWidget);
    expect(find.text('Our range'), findsOneWidget);
    expect(find.text('All products'), findsNothing);
    expect(find.text('BUY AGAIN'), findsOneWidget);
    expect(find.text('SHARE JIVO'), findsOneWidget);
    expect(find.text('Get a free bottle'), findsOneWidget);
    expect(find.text('After their first delivery'), findsOneWidget);
    expect(find.text('Share now'), findsOneWidget);
    expect(find.text('Fast delivery'), findsOneWidget);
    expect(find.textContaining('-min delivery'), findsNothing);
    expect(find.text('Track live'), findsOneWidget);
    expect(find.text('Pay on delivery'), findsOneWidget);
  });

  testWidgets('the headline keeps "in N mins" after a config headline', (
    tester,
  ) async {
    _tall(tester);
    final app = TestApp(tokens: signedInTokens);
    app.config.config = _withHome(const HomeCopy(headline: 'Jivo at home'));
    await app.pump(tester);
    final headline = tester.widget<Text>(
      find.byKey(const Key('home-headline')),
    );
    final text = headline.textSpan!.toPlainText();
    expect(text, startsWith('Jivo at home '));
    expect(text.length, greaterThan('Jivo at home '.length));
    expect(_anyText('Pure water at your door'), findsNothing);
  });

  testWidgets('products come before quick actions and the refer banner', (
    tester,
  ) async {
    _tall(tester);
    await TestApp(tokens: signedInTokens).pump(tester);
    final products = tester.getTopLeft(find.text('All products')).dy;
    final featured = tester.getTopLeft(find.byType(HomeFeaturedProductCard)).dy;
    final actions = tester
        .getTopLeft(find.byKey(const Key('home-quick-actions')))
        .dy;
    final refer = tester
        .getTopLeft(find.byKey(const Key('home-refer-banner')))
        .dy;
    final trust = tester
        .getTopLeft(find.byKey(const Key('home-trust-strip')))
        .dy;
    expect(products, lessThan(actions));
    expect(featured, lessThan(actions));
    expect(actions, lessThan(refer));
    expect(refer, lessThan(trust));
  });

  testWidgets('Home shows the featured product plus at most '
      '$homeGridLimit, and See all products opens the full list', (
    tester,
  ) async {
    _tall(tester);
    final app = TestApp(
      tokens: signedInTokens,
      catalogRepository: FakeCatalogRepository(
        latency: Duration.zero,
        pageSize: 20,
      ),
    );
    await app.pump(tester);
    final items = ProviderScope.containerOf(
      tester.element(find.byType(HomeScreen)),
    ).read(pagedProductsProvider(const AllProductsQuery())).value!.items;
    expect(items.length, greaterThan(1 + homeGridLimit));

    expect(find.byType(HomeFeaturedProductCard), findsOneWidget);
    expect(find.byType(HomeGridProductCard), findsNWidgets(homeGridLimit));
    expect(find.byKey(const Key('home-see-all-products')), findsOneWidget);
    // Home does not page: no load-more footer.
    expect(find.byType(CircularProgressIndicator), findsNothing);

    await tester.tap(find.byKey(const Key('home-see-all-products')));
    await tester.pumpAndSettle();
    expect(find.byType(AllProductsScreen), findsOneWidget);
  });

  testWidgets('the section "See all" opens the full list', (tester) async {
    _tall(tester);
    await TestApp(tokens: signedInTokens).pump(tester);
    final header = find.ancestor(
      of: find.text('All products'),
      matching: find.byType(Row),
    );
    await tester.tap(
      find.descendant(of: header.first, matching: find.text('See all')),
    );
    await tester.pumpAndSettle();
    expect(find.byType(AllProductsScreen), findsOneWidget);
  });
}
