import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/formatting/formatters.dart';
import '../../../shared/widgets/product_image.dart';
import '../../../shared/widgets/skeletons.dart';
import '../../../shared/widgets/state_views.dart';
import '../../cart/presentation/add_stepper.dart';
import '../../catalog/domain/catalog_models.dart';
import '../../catalog/presentation/catalog_controllers.dart';
import '../../catalog/presentation/widgets/price_tags.dart';
import '../../location/presentation/delivery_controller.dart'
    show currentStoreIdProvider;
import '../../catalog/presentation/widgets/product_tile.dart'
    show OutOfStockImage, bulkPriceOf, productGridMaxExtent;
import 'home_copy.dart';
import 'home_header.dart';
import 'home_product_card.dart';

/// The pack size a product is filtered by: the default pack's net
/// quantity when the server sends it ("1 L"), else its name.
String homeSizeOf(CatalogProduct product) {
  final variant = product.defaultVariant;
  final net = variant.netQuantity?.trim();
  return net == null || net.isEmpty ? variant.name : net;
}

/// The distinct sizes of [items], in the order they first appear.
List<String> homeSizesOf(List<CatalogProduct> items) => [
  ...{for (final p in items) homeSizeOf(p)},
];

const _gridPadding = 12.0;
const _gridImageHeight = 120.0;

double _scaleOf(BuildContext context) =>
    MediaQuery.textScalerOf(context).scale(14) / 14;

/// The height every [HomeGridProductCard] in [items] gets, so a grid row
/// lines up and grows with the system font size. Optional lines (MRP,
/// "Min 5", bulk price, "Only N left") get room only when some card shows
/// them.
double homeGridCardExtent(BuildContext context, List<CatalogProduct> items) {
  final scale = _scaleOf(context);
  bool any(bool Function(CatalogVariant v) test) =>
      items.any((p) => test(p.defaultVariant));
  const fixed =
      2 * _gridPadding +
      _gridImageHeight +
      10 +
      4 +
      8 +
      10 +
      kJivoMinTouchTarget;
  // Name (3 lines), size line, price.
  var text = 3 * 20.0 + 20 + 32;
  if (any((v) => displayRupees(v.mrp) != displayRupees(v.sellingPrice))) {
    text += 18;
  }
  if (any((v) => v.hasMinQty)) text += 18;
  if (any((v) => bulkPriceOf(v) != null)) text += 20;
  if (any((v) => v.lowStockUnits != null)) text += 18;
  return fixed + text * scale;
}

/// How many products Home shows in the all-products grid, under the
/// featured card. The full, paged list is the all-products screen.
const homeGridLimit = 6;

/// "All products" (home v3, near the top of Home since 2026-12-02): size
/// chips ("All" plus one per pack size in the loaded first page, filtered
/// here), the first product as a deep-green featured card and up to
/// [homeGridLimit] more in a 2-column grid. It does not page on Home: "See
/// all" and the "See all products" button open the full list.
class HomeAllProducts extends ConsumerStatefulWidget {
  const HomeAllProducts({super.key});

  @override
  ConsumerState<HomeAllProducts> createState() => _HomeAllProductsState();
}

class _HomeAllProductsState extends ConsumerState<HomeAllProducts> {
  String? _size;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final provider = pagedProductsProvider(const AllProductsQuery());
    final storeId = ref.watch(currentStoreIdProvider);
    final state = ref.watch(provider);
    final shown = switch (state) {
      AsyncData(:final value) => value,
      AsyncError(:final value?) when value.storeId == storeId => value,
      _ => null,
    };
    final title = ref.watch(homeCopyProvider).allProductsTitle;
    final header = SliverToBoxAdapter(
      child: HomeSectionHeader(
        title: title ?? l10n.allProducts,
        onSeeAll: () => context.push(Routes.allProducts),
      ),
    );
    if (shown == null) {
      return SliverMainAxisGroup(
        slivers: [
          header,
          if (state is AsyncError)
            SliverToBoxAdapter(
              child: ErrorRetryView(
                error: state.error!,
                onRetry: () => ref.invalidate(provider),
              ),
            )
          else
            const SliverToBoxAdapter(
              child: SizedBox(
                height: 300,
                child: ProductGridSkeleton(count: 2),
              ),
            ),
        ],
      );
    }
    if (shown.items.isEmpty) {
      return SliverMainAxisGroup(
        slivers: [
          header,
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.all(JivoSpacing.lg),
              child: Center(child: Text(l10n.productsEmpty)),
            ),
          ),
        ],
      );
    }

    final sizes = homeSizesOf(shown.items);
    // A size that is gone after a refresh falls back to All.
    final size = sizes.contains(_size) ? _size : null;
    final items = size == null
        ? shown.items
        : [
            for (final p in shown.items)
              if (homeSizeOf(p) == size) p,
          ];
    final rest = items.skip(1).take(homeGridLimit).toList();
    final more = items.length > 1 + homeGridLimit || shown.hasMore;

    return SliverMainAxisGroup(
      slivers: [
        header,
        if (sizes.length > 1)
          SliverToBoxAdapter(
            child: _SizeChips(
              sizes: sizes,
              selected: size,
              onSelected: (value) => setState(() => _size = value),
            ),
          ),
        if (items.isEmpty)
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.all(JivoSpacing.lg),
              child: Center(child: Text(l10n.homeProductsFilteredEmpty)),
            ),
          )
        else
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(
                CustomerShape.screenPadding,
                0,
                CustomerShape.screenPadding,
                JivoSpacing.md,
              ),
              child: HomeFeaturedProductCard(product: items.first),
            ),
          ),
        if (rest.isNotEmpty)
          SliverPadding(
            padding: const EdgeInsets.symmetric(
              horizontal: CustomerShape.screenPadding,
            ),
            sliver: SliverGrid.builder(
              key: const Key('all-products-grid'),
              gridDelegate: SliverGridDelegateWithMaxCrossAxisExtent(
                maxCrossAxisExtent: productGridMaxExtent(context),
                mainAxisExtent: homeGridCardExtent(context, rest),
                crossAxisSpacing: JivoSpacing.md,
                mainAxisSpacing: JivoSpacing.md,
              ),
              itemCount: rest.length,
              itemBuilder: (_, i) =>
                  HomeGridProductCard(product: rest[i], tint: i),
            ),
          ),
        if (more)
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(
                CustomerShape.screenPadding,
                JivoSpacing.lg,
                CustomerShape.screenPadding,
                0,
              ),
              child: OutlinedButton.icon(
                key: const Key('home-see-all-products'),
                onPressed: () => context.push(Routes.allProducts),
                style: OutlinedButton.styleFrom(
                  minimumSize: const Size.fromHeight(kJivoMinTouchTarget),
                  foregroundColor: context.customerColors.brandGreen,
                  side: BorderSide(
                    color: context.customerColors.brandGreen,
                    width: 1.5,
                  ),
                ),
                icon: const Icon(Icons.arrow_forward_rounded),
                iconAlignment: IconAlignment.end,
                label: Text(l10n.homeSeeAllProducts),
              ),
            ),
          ),
      ],
    );
  }
}

/// "All", "1 L", "500 ml", ... as pills; the selected one deep green.
class _SizeChips extends StatelessWidget {
  const _SizeChips({
    required this.sizes,
    required this.selected,
    required this.onSelected,
  });

  final List<String> sizes;
  final String? selected;
  final ValueChanged<String?> onSelected;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    Widget chip(String? value, String label) {
      final on = value == selected;
      return Semantics(
        button: true,
        selected: on,
        label: value == null ? label : l10n.homeFilterSemantics(label),
        excludeSemantics: true,
        child: Material(
          key: ValueKey('home-size-${value ?? 'all'}'),
          color: on ? cc.deepGreen : cc.cardSurface,
          shape: StadiumBorder(
            side: BorderSide(
              color: on ? cc.deepGreen : cc.mintTint,
              width: 1.5,
            ),
          ),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: () => onSelected(value),
            child: ConstrainedBox(
              constraints: const BoxConstraints(
                minHeight: kJivoMinTouchTarget,
                minWidth: 64,
              ),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 18),
                child: Center(
                  widthFactor: 1,
                  child: Text(
                    label,
                    style: theme.textTheme.labelLarge?.copyWith(
                      color: on ? Colors.white : cc.ink,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      );
    }

    return SizedBox(
      height: kJivoMinTouchTarget * _scaleOf(context).clamp(1.0, 1.6) + 16,
      child: ListView(
        key: const Key('home-size-chips'),
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.fromLTRB(
          CustomerShape.screenPadding,
          0,
          CustomerShape.screenPadding,
          JivoSpacing.md,
        ),
        children: [
          chip(null, l10n.homeFilterAll),
          for (final size in sizes) ...[
            const SizedBox(width: JivoSpacing.sm),
            chip(size, size),
          ],
        ],
      ),
    );
  }
}

/// The pack line: "1 L x 12", plus the server's unit price ("₹9.17/1 L")
/// when it sends one.
String _sizeLine(AppLocalizations l10n, CatalogProduct product) {
  final variant = product.defaultVariant;
  final size = product.hasOptions
      ? l10n.variantOptions(variant.name, product.variants.length)
      : variant.name;
  final unit = variant.unitPrice;
  return unit == null
      ? size
      : '$size · ${l10n.unitPrice(displayRupees(unit.amount), unit.per)}';
}

/// The price in bold, "/carton", and the struck-out MRP when it differs.
class _Price extends StatelessWidget {
  const _Price({
    required this.variant,
    required this.color,
    required this.muted,
    required this.style,
  });

  final CatalogVariant variant;
  final Color color;
  final Color muted;
  final TextStyle? style;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final selling = displayRupees(variant.sellingPrice);
    final listed = displayRupees(variant.mrp);
    return Wrap(
      crossAxisAlignment: WrapCrossAlignment.end,
      spacing: JivoSpacing.xs,
      children: [
        FittedBox(
          fit: BoxFit.scaleDown,
          child: Row(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.baseline,
            textBaseline: TextBaseline.alphabetic,
            children: [
              Text(
                selling,
                semanticsLabel: l10n.priceSemantics(selling),
                style: style?.copyWith(
                  color: color,
                  fontWeight: FontWeight.w800,
                  fontFeatures: const [FontFeature.tabularFigures()],
                ),
              ),
              const SizedBox(width: 3),
              Text(
                l10n.perCarton,
                style: theme.textTheme.bodySmall?.copyWith(
                  color: muted,
                  fontWeight: FontWeight.w500,
                ),
              ),
            ],
          ),
        ),
        if (listed != selling)
          Text(
            listed,
            semanticsLabel: l10n.mrpSemantics(listed),
            style: theme.textTheme.bodySmall?.copyWith(
              color: muted,
              decoration: TextDecoration.lineThrough,
              decorationColor: muted,
            ),
          ),
      ],
    );
  }
}

/// "Min 5", the bulk price and "Only N left", each when it applies.
List<Widget> _extraLines(
  BuildContext context,
  CatalogProduct product, {
  required Color accent,
  required Color warning,
}) {
  final l10n = AppLocalizations.of(context);
  final theme = Theme.of(context);
  final variant = product.defaultVariant;
  final bulk = bulkPriceOf(variant);
  final unitsLeft = variant.lowStockUnits;
  return [
    if (variant.hasMinQty) MinQtyHint(variant: variant, compact: true),
    if (bulk != null)
      Text(
        l10n.bulkPriceFrom(displayRupees(bulk.price), bulk.from),
        key: ValueKey('bulk-${product.id}'),
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: theme.textTheme.labelMedium?.copyWith(
          color: accent,
          fontWeight: FontWeight.w700,
        ),
      ),
    if (unitsLeft != null)
      Text(
        l10n.onlyLeft(unitsLeft),
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: theme.textTheme.labelMedium?.copyWith(color: warning),
      ),
  ];
}

/// The first product, large, on deep green: photo on a pale well with the
/// veg mark, name, pack line, price "/carton" and a yellow ADD / stepper.
class HomeFeaturedProductCard extends StatelessWidget {
  const HomeFeaturedProductCard({required this.product, super.key});

  final CatalogProduct product;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final base = Theme.of(context);
    final cc = context.customerColors;
    // Light text for the shared labels (Min 5, Out of stock, Cart coming
    // soon) on the deep green.
    final theme = base.copyWith(
      colorScheme: base.colorScheme.copyWith(
        onSurface: Colors.white,
        onSurfaceVariant: cc.mintTint,
        error: cc.peachTint,
      ),
    );
    final variant = product.defaultVariant;
    final large = _scaleOf(context) >= 1.5;

    Widget image(double height) => Container(
      height: height,
      decoration: BoxDecoration(
        color: cc.aquaLight,
        borderRadius: BorderRadius.circular(18),
      ),
      clipBehavior: Clip.antiAlias,
      child: Stack(
        children: [
          Positioned.fill(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: OutOfStockImage(
                outOfStock: !product.inStock,
                child: ProductImage(
                  url: variant.imageUrl ?? product.imageUrl,
                  onWell: true,
                ),
              ),
            ),
          ),
          Positioned(
            right: 8,
            top: 8,
            child: VegMark(isVeg: product.isVeg, size: 14),
          ),
        ],
      ),
    );

    final details = MergeSemantics(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            product.name,
            maxLines: 3,
            overflow: TextOverflow.ellipsis,
            style: theme.textTheme.titleMedium?.copyWith(
              color: Colors.white,
              fontWeight: FontWeight.w800,
              height: 1.25,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            _sizeLine(l10n, product),
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: theme.textTheme.bodyMedium?.copyWith(color: cc.mintTint),
          ),
          const SizedBox(height: JivoSpacing.sm),
          _Price(
            variant: variant,
            color: Colors.white,
            muted: cc.mintTint,
            style: theme.textTheme.headlineSmall,
          ),
          ..._extraLines(
            context,
            product,
            accent: cc.yellow,
            warning: cc.peachTint,
          ),
        ],
      ),
    );

    final control = HomeCartControl(
      product: product,
      tone: HomeControlTone.onDark,
    );

    return Theme(
      data: theme,
      child: Material(
        key: ValueKey('featured-${product.id}'),
        color: cc.deepGreen,
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () => context.push(Routes.product(product.slug)),
          child: Padding(
            padding: const EdgeInsets.all(JivoSpacing.lg),
            child: LayoutBuilder(
              builder: (context, constraints) {
                final stacked = large || constraints.maxWidth < 280;
                if (stacked) {
                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      image(150),
                      const SizedBox(height: JivoSpacing.md),
                      details,
                      const SizedBox(height: JivoSpacing.md),
                      control,
                    ],
                  );
                }
                final imageWidth = (constraints.maxWidth * 0.4).clamp(
                  100.0,
                  150.0,
                );
                return Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    SizedBox(
                      width: imageWidth,
                      child: image(imageWidth * 1.15),
                    ),
                    const SizedBox(width: JivoSpacing.lg),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          details,
                          const SizedBox(height: JivoSpacing.md),
                          control,
                        ],
                      ),
                    ),
                  ],
                );
              },
            ),
          ),
        ),
      ),
    );
  }
}

/// A grid card (home v3): tinted photo well with the veg mark, name, pack
/// line, price "/carton", and ADD that turns into − qty +.
class HomeGridProductCard extends StatelessWidget {
  const HomeGridProductCard({required this.product, this.tint = 0, super.key});

  final CatalogProduct product;

  /// Picks the well tint, so neighbours differ.
  final int tint;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final variant = product.defaultVariant;
    final wells = [cc.aquaTint, cc.creamTint, cc.mintTint, cc.peachTint];
    final discount = variant.discountPercent;

    final image = Container(
      height: _gridImageHeight,
      width: double.infinity,
      decoration: BoxDecoration(
        color: wells[tint % wells.length],
        borderRadius: BorderRadius.circular(16),
      ),
      clipBehavior: Clip.antiAlias,
      child: Stack(
        children: [
          Positioned.fill(
            child: Padding(
              padding: const EdgeInsets.all(10),
              child: OutOfStockImage(
                outOfStock: !product.inStock,
                child: ProductImage(
                  url: variant.imageUrl ?? product.imageUrl,
                  onWell: true,
                ),
              ),
            ),
          ),
          if (discount > 0)
            Positioned(
              left: 6,
              top: 6,
              child: DiscountBadge(percent: discount),
            ),
          Positioned(
            right: 8,
            top: 8,
            child: VegMark(isVeg: product.isVeg, size: 14),
          ),
        ],
      ),
    );

    return Material(
      key: ValueKey('tile-${product.id}'),
      color: cc.cardSurface,
      elevation: 2,
      shadowColor: cc.greenShadow,
      borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: () => context.push(Routes.product(product.slug)),
        child: Padding(
          padding: const EdgeInsets.all(_gridPadding),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              MergeSemantics(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    image,
                    const SizedBox(height: 10),
                    Text(
                      product.name,
                      maxLines: 3,
                      overflow: TextOverflow.ellipsis,
                      style: theme.textTheme.bodyLarge?.copyWith(
                        color: cc.ink,
                        fontWeight: FontWeight.w700,
                        height: 1.25,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      _sizeLine(l10n, product),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: cc.inkMuted,
                      ),
                    ),
                    const SizedBox(height: 8),
                    _Price(
                      variant: variant,
                      color: cc.deepGreen,
                      muted: cc.inkMuted,
                      style: theme.textTheme.titleLarge,
                    ),
                    ..._extraLines(
                      context,
                      product,
                      accent: cc.brandGreen,
                      warning: theme.colorScheme.error,
                    ),
                  ],
                ),
              ),
              const Spacer(),
              const SizedBox(height: 10),
              HomeCartControl(product: product, tone: HomeControlTone.brand),
            ],
          ),
        ),
      ),
    );
  }
}
