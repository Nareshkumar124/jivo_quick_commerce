import 'dart:async';

import 'package:flutter_cache_manager/flutter_cache_manager.dart';
import 'package:flutter_test/flutter_test.dart';

/// Stands in for the product photo disk cache in tests: nothing is fetched
/// and no plugin (sqflite, path_provider) is called. Every load fails, so
/// [ProductImage] shows its placeholder, like `Image.network` did under
/// flutter_test (which answers every request with HTTP 400).
class FakeImageCacheManager extends Fake implements BaseCacheManager {
  /// The URLs that were asked for, in order.
  final List<String> requested = [];

  @override
  Stream<FileResponse> getFileStream(
    String url, {
    String? key,
    Map<String, String>? headers,
    bool withProgress = false,
  }) {
    requested.add(url);
    return Stream<FileResponse>.error(
      HttpExceptionWithStatus(404, 'No network in tests', uri: Uri.parse(url)),
    );
  }
}
