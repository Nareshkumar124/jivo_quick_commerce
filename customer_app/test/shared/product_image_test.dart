import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:customer_app/app/theme.dart';
import 'package:customer_app/shared/widgets/product_image.dart';

import '../helpers/fake_image_cache.dart';

void main() {
  late FakeImageCacheManager cache;

  setUp(() {
    cache = FakeImageCacheManager();
    ProductImage.cacheManager = cache;
  });

  Widget host(bool onWell, {String? url = 'http://localhost/x.png'}) =>
      MaterialApp(
        home: Center(
          child: SizedBox(
            width: 56,
            height: 80,
            child: ProductImage(url: url, onWell: onWell),
          ),
        ),
      );

  testWidgets('onWell wraps the image in a multiply filter', (tester) async {
    await tester.pumpWidget(host(true));
    final filter = tester.widget<ColorFiltered>(find.byType(ColorFiltered));
    expect(
      filter.colorFilter,
      ColorFilter.mode(const CustomerColors().imageWell, BlendMode.multiply),
    );
  });

  testWidgets('without onWell there is no filter', (tester) async {
    await tester.pumpWidget(host(false));
    expect(find.byType(ColorFiltered), findsNothing);
  });

  testWidgets('loads through the disk cache, decoded at the drawn width', (
    tester,
  ) async {
    tester.view.devicePixelRatio = 2;
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(host(false));

    final image = tester.widget<CachedNetworkImage>(
      find.byType(CachedNetworkImage),
    );
    expect(image.cacheManager, same(cache));
    expect(image.memCacheWidth, 112);
    expect(image.memCacheHeight, isNull);
    expect(image.useOldImageOnUrlChange, isTrue);

    await tester.pumpAndSettle();
    expect(cache.requested, ['http://localhost/x.png']);
  });

  testWidgets('a failed load shows the placeholder', (tester) async {
    await tester.pumpWidget(host(false));
    await tester.pumpAndSettle();
    expect(find.byIcon(Icons.shopping_basket_outlined), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('no URL shows the placeholder without loading', (tester) async {
    await tester.pumpWidget(host(false, url: null));
    expect(find.byType(CachedNetworkImage), findsNothing);
    expect(find.byIcon(Icons.shopping_basket_outlined), findsOneWidget);
    expect(cache.requested, isEmpty);
  });
}
