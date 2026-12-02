import 'package:customer_app/app/bootstrap.dart';
import 'package:customer_app/features/cart/data/fake_commerce_backend.dart';
import 'package:customer_app/features/catalog/data/fake_catalog_repository.dart';
import 'package:customer_app/features/catalog/domain/catalog_models.dart';
import 'package:customer_app/features/catalog/presentation/catalog_controllers.dart';
import 'package:customer_app/features/home/presentation/home_all_products.dart';
import 'package:customer_app/features/home/presentation/home_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../helpers/test_app.dart';

/// Home v3 (design "Customer app – Home", 2026-12-02).

void _tall(WidgetTester tester, {Size size = const Size(800, 7000)}) {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
}

/// The fake catalog without previously bought products.
class _NoBuyAgain extends FakeCatalogRepository {
  _NoBuyAgain() : super(latency: Duration.zero);

  @override
  Future<HomeFeed> home() async {
    final feed = await super.home();
    return HomeFeed(
      store: feed.store,
      banners: feed.banners,
      categories: feed.categories,
      collections: feed.collections,
    );
  }
}

List<CatalogProduct> _allProducts(WidgetTester tester) =>
    ProviderScope.containerOf(tester.element(find.byType(HomeScreen)))
        .read(pagedProductsProvider(const AllProductsQuery()))
        .value!
        .items;

Finder _productCard(CatalogProduct p) => find.byWidgetPredicate(
  (w) =>
      w.key == ValueKey('featured-${p.id}') ||
      (w is HomeGridProductCard && w.product.id == p.id),
);

void main() {
  setUpAll(initializeFormatting);

  testWidgets('no order in progress: no live order card', (tester) async {
    _tall(tester);
    await TestApp(tokens: signedInTokens).pump(tester);
    expect(find.byKey(const Key('home-live-order')), findsNothing);
    expect(find.byKey(const Key('home-order-progress')), findsNothing);
  });

  testWidgets('an order in progress shows the live order card', (tester) async {
    _tall(tester);
    final backend = FakeCommerceBackend(latency: Duration.zero)
      ..seedDemoOrders();
    await TestApp(tokens: signedInTokens, commerce: backend).pump(tester);
    expect(find.byKey(const Key('home-live-order')), findsOneWidget);
    expect(find.byKey(const Key('home-order-progress')), findsOneWidget);
    // The card sits right under the header.
    expect(
      tester.getTopLeft(find.byKey(const Key('home-live-order'))).dy,
      lessThanOrEqualTo(
        tester.getBottomLeft(find.byKey(const Key('home-header'))).dy,
      ),
    );
  });

  testWidgets('without previously bought products there is no "Your usual"', (
    tester,
  ) async {
    _tall(tester);
    await TestApp(
      tokens: signedInTokens,
      catalogRepository: _NoBuyAgain(),
    ).pump(tester);
    expect(find.byKey(const Key('home-quick-actions')), findsOneWidget);
    expect(find.byKey(const Key('home-your-usual')), findsNothing);
  });

  testWidgets('Your usual: Reorder adds one carton of the default pack', (
    tester,
  ) async {
    _tall(tester);
    final app = TestApp(tokens: signedInTokens);
    await app.pump(tester);
    expect(find.byKey(const Key('home-your-usual')), findsOneWidget);
    expect(find.text('YOUR USUAL'), findsOneWidget);
    expect(find.byKey(const Key('cart-bar')), findsNothing);

    await tester.tap(find.byKey(const Key('home-reorder')));
    await tester.pumpAndSettle();

    final cart = await app.cart.load();
    // Product 1 (Jivo Canola Oil): its default pack is variant 101.
    expect(cart.quantityOf(101), 1);
    expect(find.byKey(const Key('cart-bar')), findsOneWidget);
    expect(find.text('Added to cart'), findsOneWidget);
  });

  testWidgets('size chips: All plus one per pack size; a chip filters the '
      'products', (tester) async {
    _tall(tester);
    await TestApp(tokens: signedInTokens).pump(tester);
    final items = _allProducts(tester);
    final sizes = homeSizesOf(items);
    expect(sizes.length, greaterThan(1));

    expect(find.byKey(const ValueKey('home-size-all')), findsOneWidget);
    for (final size in sizes) {
      expect(find.byKey(ValueKey('home-size-$size')), findsOneWidget);
    }
    // All: every product shows.
    for (final p in items) {
      expect(_productCard(p), findsOneWidget, reason: p.name);
    }

    final size = sizes[1];
    await tester.tap(find.byKey(ValueKey('home-size-$size')));
    await tester.pumpAndSettle();
    for (final p in items) {
      expect(
        _productCard(p),
        homeSizeOf(p) == size ? findsOneWidget : findsNothing,
        reason: '${p.name} (${homeSizeOf(p)})',
      );
    }

    await tester.tap(find.byKey(const ValueKey('home-size-all')));
    await tester.pumpAndSettle();
    for (final p in items) {
      expect(_productCard(p), findsOneWidget, reason: p.name);
    }
  });

  testWidgets('the first product is the featured card, the rest the grid', (
    tester,
  ) async {
    _tall(tester);
    await TestApp(tokens: signedInTokens).pump(tester);
    final items = _allProducts(tester);
    expect(find.byKey(ValueKey('featured-${items.first.id}')), findsOneWidget);
    expect(find.byType(HomeGridProductCard), findsNWidgets(items.length - 1));
  });

  testWidgets('a grid card: ADD turns into − qty +', (tester) async {
    _tall(tester);
    final app = TestApp(tokens: signedInTokens);
    await app.pump(tester);
    final items = _allProducts(tester);
    final product = items.skip(1).firstWhere((p) => !p.hasOptions && p.inStock);
    final id = product.defaultVariant.id;
    final card = find.byWidgetPredicate(
      (w) => w is HomeGridProductCard && w.product.id == product.id,
    );
    final add = find.descendant(
      of: card,
      matching: find.byKey(ValueKey('add-$id')),
    );
    expect(add, findsOneWidget);
    expect(tester.getSize(add).height, greaterThanOrEqualTo(44));

    await tester.tap(add);
    await tester.pumpAndSettle();

    expect(
      find.descendant(of: card, matching: find.byKey(ValueKey('add-$id'))),
      findsNothing,
    );
    expect(
      find.descendant(
        of: card,
        matching: find.byKey(ValueKey('step-plus-$id')),
      ),
      findsOneWidget,
    );
    final quantity = (await app.cart.load()).quantityOf(id);
    expect(quantity, greaterThanOrEqualTo(1));
    expect(
      tester
          .widget<Text>(
            find.descendant(
              of: card,
              matching: find.byKey(ValueKey('qty-$id')),
            ),
          )
          .data,
      '$quantity',
    );

    await tester.tap(
      find.descendant(
        of: card,
        matching: find.byKey(ValueKey('step-plus-$id')),
      ),
    );
    await tester.pumpAndSettle();
    expect((await app.cart.load()).quantityOf(id), quantity + 1);
  });

  for (final width in [320.0, 360.0]) {
    for (final scale in [1.0, 2.0]) {
      testWidgets('with an order in progress the home fits at '
          '${width.toInt()} dp, ${scale}x text', (tester) async {
        _tall(tester, size: Size(width, 640));
        tester.platformDispatcher.textScaleFactorTestValue = scale;
        addTearDown(tester.platformDispatcher.clearAllTestValues);
        final backend = FakeCommerceBackend(latency: Duration.zero)
          ..seedDemoOrders();
        await TestApp(tokens: signedInTokens, commerce: backend).pump(tester);
        expect(find.byKey(const Key('home-live-order')), findsOneWidget);
        expect(tester.takeException(), isNull);
        for (var i = 0; i < 30; i++) {
          await tester.drag(
            find.byType(CustomScrollView).first,
            const Offset(0, -500),
          );
          await tester.pump();
        }
        expect(tester.takeException(), isNull);
      });
    }
  }
}
