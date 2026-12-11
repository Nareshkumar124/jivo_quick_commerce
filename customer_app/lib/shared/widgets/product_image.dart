import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:flutter_cache_manager/flutter_cache_manager.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../app/theme.dart';

/// Every product, category and banner image goes through this widget. Photos
/// are kept in an on-disk cache ([ProductImage.cacheManager]) so they show
/// straight away on the next launch. Without a URL (placeholder data) or on a
/// load error it shows a neutral placeholder. Decorative: callers provide the
/// semantics.
class ProductImage extends StatelessWidget {
  const ProductImage({
    required this.url,
    this.fit = BoxFit.contain,
    this.icon = Icons.shopping_basket_outlined,
    this.onWell = false,
    super.key,
  });

  final String? url;
  final BoxFit fit;

  /// Shown in the placeholder.
  final IconData icon;

  /// The image sits on the tinted image well: multiply the well colour in so
  /// the white photo background takes the well colour (bottle looks cut out).
  final bool onWell;

  /// The disk cache for catalog photos: its own store (not the default
  /// `libCachedImageData` one) with a size cap, so it cannot grow without
  /// limit. A photo is re-checked with the server after [Config.stalePeriod].
  static final BaseCacheManager _defaultCacheManager = CacheManager(
    Config(
      'jivoProductImages',
      stalePeriod: const Duration(days: 14),
      maxNrOfCacheObjects: 500,
    ),
  );

  static BaseCacheManager? _cacheManagerOverride;

  /// The cache every [ProductImage] loads through.
  static BaseCacheManager get cacheManager =>
      _cacheManagerOverride ?? _defaultCacheManager;

  /// Tests swap in a fake so no image is fetched and no plugin (sqflite,
  /// path_provider) is called. `null` restores the real cache.
  @visibleForTesting
  static set cacheManager(BaseCacheManager? value) =>
      _cacheManagerOverride = value;

  @override
  Widget build(BuildContext context) {
    final placeholder = _Placeholder(icon: icon);
    final source = url;
    if (source == null || source.isEmpty) return placeholder;
    // Decoded at the size it is drawn (CA-15): a 1000 px photo in a 56 dp
    // thumbnail costs 56 dp x devicePixelRatio, not the full bitmap. Only one
    // side is set so the aspect ratio is kept. Decoded images stay in Flutter's
    // in-memory image cache; the downloaded file stays in the disk cache.
    return LayoutBuilder(
      builder: (context, constraints) {
        final ratio = MediaQuery.devicePixelRatioOf(context);
        final width = constraints.maxWidth;
        final height = constraints.maxHeight;
        final cacheWidth = width.isFinite && width > 0
            ? (width * ratio).round()
            : null;
        final cacheHeight =
            cacheWidth == null && height.isFinite && height > 0
            ? (height * ratio).round()
            : null;
        final image = ExcludeSemantics(
          child: CachedNetworkImage(
            imageUrl: source,
            cacheManager: cacheManager,
            fit: fit,
            memCacheWidth: cacheWidth,
            memCacheHeight: cacheHeight,
            // Keeps the old frame while a rebuilt tile reloads (no flash).
            useOldImageOnUrlChange: true,
            // A photo already in memory shows at once; a fresh one fades in
            // quickly over the placeholder.
            fadeInDuration: const Duration(milliseconds: 150),
            fadeOutDuration: Duration.zero,
            placeholder: (_, _) => placeholder,
            errorWidget: (_, _, _) => placeholder,
            // A missing photo already shows the placeholder; without a
            // listener a load that fails after the tile scrolled away is
            // reported as an app error (noise in Sentry).
            errorListener: (_) {},
          ),
        );
        if (!onWell) return image;
        return ColorFiltered(
          colorFilter: ColorFilter.mode(
            context.customerColors.imageWell,
            BlendMode.multiply,
          ),
          child: image,
        );
      },
    );
  }
}

class _Placeholder extends StatelessWidget {
  const _Placeholder({required this.icon});

  final IconData icon;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return ExcludeSemantics(
      child: DecoratedBox(
        decoration: BoxDecoration(
          color: scheme.surfaceContainerHighest,
          borderRadius: BorderRadius.circular(JivoRadii.sm),
        ),
        child: Center(
          child: Icon(icon, size: 32, color: scheme.onSurfaceVariant),
        ),
      ),
    );
  }
}
