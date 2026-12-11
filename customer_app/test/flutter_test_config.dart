import 'dart:async';

import 'package:customer_app/shared/widgets/product_image.dart';

import 'helpers/fake_image_cache.dart';

/// Runs before every test file: product photos load through a fake cache so
/// no test touches the network or the cache's database plugin.
Future<void> testExecutable(FutureOr<void> Function() testMain) async {
  ProductImage.cacheManager = FakeImageCacheManager();
  await testMain();
}
