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
import '../../analytics/domain/funnel_event.dart';
import '../../analytics/presentation/funnel_tracking.dart';
import '../../cart/presentation/add_stepper.dart';
import '../../cart/presentation/cart_bar.dart';
import '../domain/catalog_models.dart';
import 'catalog_controllers.dart';
import 'widgets/catalog_style.dart';
import 'widgets/price_tags.dart';
import 'widgets/price_tiers_table.dart';
import 'widgets/product_tile.dart';

/// Product detail (`03 §2.6`): gallery with zoom, variant chips with price
/// and stock, ADD stepper, "You save", highlights, description, label
/// information and similar products.
class ProductDetailScreen extends ConsumerWidget {
  const ProductDetailScreen({required this.slug, super.key});

  final String slug;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final product = ref.watch(productDetailProvider(slug));
    return Scaffold(
      backgroundColor: context.customerColors.pageBackground,
      appBar: catalogAppBar(
        context,
        actions: [
          CatalogSearchAction(
            tooltip: l10n.searchFieldHint,
            onPressed: () => context.push(Routes.search),
          ),
        ],
      ),
      bottomNavigationBar: const CartBar(),
      body: switch (product) {
        AsyncData(:final value) => _ProductBody(product: value),
        AsyncError(:final error)
            when ApiError.from(error).code == ApiErrorCode.notFound =>
          EmptyView(
            message: l10n.productNotFound,
            icon: Icons.inventory_2_outlined,
          ),
        AsyncError(:final error) => ErrorRetryView(
          error: error,
          onRetry: () => ref.invalidate(productDetailProvider(slug)),
        ),
        _ => const SkeletonSemantics(
          child: Padding(
            padding: EdgeInsets.all(CustomerShape.screenPadding),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                SkeletonBox(height: 280, width: double.infinity),
                SizedBox(height: JivoSpacing.lg),
                SkeletonBox(height: 22, width: 220),
                SizedBox(height: JivoSpacing.md),
                SkeletonBox(height: 40, width: 160),
                SizedBox(height: JivoSpacing.lg),
                SkeletonBox(height: 48, width: double.infinity),
              ],
            ),
          ),
        ),
      },
    );
  }
}

class _ProductBody extends ConsumerStatefulWidget {
  const _ProductBody({required this.product});

  final ProductDetail product;

  @override
  ConsumerState<_ProductBody> createState() => _ProductBodyState();
}

class _ProductBodyState extends ConsumerState<_ProductBody> {
  late CatalogVariant _variant = widget.product.defaultVariant;

  @override
  void initState() {
    super.initState();
    // Once per product shown (the screen's data loaded).
    trackWidgetEvent(ref, FunnelEvent.productView, {
      'product_id': widget.product.id,
      'variant_id': _variant.id,
    });
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final product = widget.product;
    final variant = _variant;
    final discount = variant.discountPercent;
    final unitsLeft = variant.lowStockUnits;
    final unitPrice = variant.unitPrice;

    final cc = context.customerColors;
    Widget heading(String text, {bool first = false}) => Padding(
      padding: EdgeInsets.only(
        top: first ? 0 : JivoSpacing.lg,
        bottom: JivoSpacing.sm,
      ),
      child: Semantics(
        header: true,
        child: Text(text, style: catalogHeadingStyle(context)),
      ),
    );
    const gap = SizedBox(height: CustomerShape.sectionGap);
    // Page padding for everything but the similar-products rail, which
    // scrolls edge to edge with its own padding.
    Widget pad(Widget child) => Padding(
      padding: const EdgeInsets.symmetric(
        horizontal: CustomerShape.screenPadding,
      ),
      child: child,
    );

    final label = product.label;
    final infoRows = [
      (l10n.ingredients, label.ingredients),
      (l10n.shelfLife, label.shelfLife),
      (l10n.storageInfo, label.storageInstructions),
      (l10n.countryOfOrigin, label.countryOfOrigin),
      (l10n.manufacturedBy, label.manufacturer),
      (l10n.marketedBy, label.marketer),
      (l10n.importedBy, label.importer),
      (l10n.consumerCare, label.consumerCare),
      (l10n.fssaiLicence, label.fssaiLicenseNo),
    ].where((row) => row.$2.trim().isNotEmpty).toList();
    final nutrition = label.nutrition;

    final hasDetails =
        product.highlights.isNotEmpty || product.description.trim().isNotEmpty;
    final hasInfo = infoRows.isNotEmpty || nutrition != null;

    return ListView(
      padding: const EdgeInsets.only(
        top: JivoSpacing.sm,
        bottom: CustomerShape.sectionGap,
      ),
      children: [
        pad(
          _Gallery(
            key: ValueKey('gallery-for-${variant.id}'),
            urls: variant.images,
          ),
        ),
        const SizedBox(height: JivoSpacing.lg),
        pad(
          CatalogCard(
            padding: const EdgeInsets.all(CustomerShape.screenPadding),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: Semantics(
                        header: true,
                        child: Text(
                          product.name,
                          style: theme.textTheme.titleLarge?.copyWith(
                            color: cc.ink,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: JivoSpacing.sm),
                    Padding(
                      padding: const EdgeInsets.only(top: 4),
                      child: VegMarkWithLabel(isVeg: product.isVeg),
                    ),
                  ],
                ),
                Text(
                  product.brand,
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: cc.inkSecondary,
                  ),
                ),
                if (product.shortDescription.trim().isNotEmpty) ...[
                  const SizedBox(height: JivoSpacing.xs),
                  Text(
                    product.shortDescription,
                    style: TextStyle(color: cc.inkSecondary),
                  ),
                ],
                if (product.variants.length > 1) ...[
                  heading(l10n.packSize),
                  Wrap(
                    spacing: JivoSpacing.sm,
                    runSpacing: JivoSpacing.sm,
                    children: [
                      for (final v in product.variants)
                        ChoiceChip(
                          key: ValueKey('variant-${v.id}'),
                          selected: v.id == variant.id,
                          showCheckmark: false,
                          backgroundColor: cc.cardSurface,
                          selectedColor: cc.mintTint,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(
                              CustomerShape.buttonRadius,
                            ),
                            side: BorderSide(
                              color: v.id == variant.id
                                  ? cc.brandGreen
                                  : cc.mintTint,
                              width: v.id == variant.id ? 1.5 : 1,
                            ),
                          ),
                          onSelected: (_) => setState(() => _variant = v),
                          label: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Text(
                                v.name,
                                style: TextStyle(
                                  color: cc.ink,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                              Text(
                                v.inStock
                                    ? displayRupees(v.sellingPrice)
                                    : l10n.outOfStock,
                                style: theme.textTheme.labelSmall?.copyWith(
                                  color: cc.inkSecondary,
                                ),
                              ),
                            ],
                          ),
                        ),
                    ],
                  ),
                ],
                const SizedBox(height: JivoSpacing.lg),
                Row(
                  children: [
                    Expanded(
                      child: MergeSemantics(
                        child: PriceLine(
                          price: variant.sellingPrice,
                          mrp: variant.mrp,
                          large: true,
                        ),
                      ),
                    ),
                    if (discount > 0) DiscountBadge(percent: discount),
                  ],
                ),
                if (unitPrice != null)
                  Text(
                    l10n.unitPrice(
                      displayRupees(unitPrice.amount),
                      unitPrice.per,
                    ),
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: cc.inkSecondary,
                    ),
                  ),
                if (!isZeroAmount(variant.discountAmount))
                  Padding(
                    padding: const EdgeInsets.only(top: JivoSpacing.xs),
                    child: DecoratedBox(
                      decoration: ShapeDecoration(
                        color: cc.mintTint,
                        shape: const StadiumBorder(),
                      ),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 4,
                        ),
                        child: Text(
                          l10n.youSave(displayRupees(variant.discountAmount)),
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: cc.brandGreen,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ),
                    ),
                  ),
                if (unitsLeft != null)
                  Text(
                    l10n.onlyLeft(unitsLeft),
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.colorScheme.error,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                if (variant.hasMinQty) ...[
                  const SizedBox(height: JivoSpacing.sm),
                  MinQtyHint(variant: variant),
                ],
                const SizedBox(height: JivoSpacing.md),
                AddStepper(
                  key: ValueKey('pdp-${variant.id}'),
                  variant: variant,
                  productName: product.name,
                ),
                // Volume (slab) prices of the selected size, as the server
                // sends them.
                if (variant.hasPriceTiers) ...[
                  const SizedBox(height: JivoSpacing.lg),
                  PriceTiersTable(
                    key: ValueKey('price-tiers-${variant.id}'),
                    tiers: variant.priceTiers,
                  ),
                ],
              ],
            ),
          ),
        ),
        if (hasDetails) ...[
          gap,
          pad(
            CatalogCard(
              padding: const EdgeInsets.all(CustomerShape.screenPadding),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (product.highlights.isNotEmpty) ...[
                    heading(l10n.highlights, first: true),
                    for (final line in product.highlights)
                      Padding(
                        padding: const EdgeInsets.only(bottom: JivoSpacing.sm),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            ExcludeSemantics(
                              child: Padding(
                                padding: const EdgeInsets.only(
                                  top: 2,
                                  right: JivoSpacing.sm,
                                ),
                                child: Icon(
                                  Icons.check_circle_rounded,
                                  size: 18,
                                  color: cc.brandGreen,
                                ),
                              ),
                            ),
                            Expanded(
                              child: Text(
                                line,
                                style: TextStyle(color: cc.ink),
                              ),
                            ),
                          ],
                        ),
                      ),
                  ],
                  if (product.description.trim().isNotEmpty) ...[
                    heading(
                      l10n.description,
                      first: product.highlights.isEmpty,
                    ),
                    Text(
                      product.description,
                      style: TextStyle(color: cc.inkSecondary, height: 1.45),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
        if (hasInfo) ...[
          gap,
          pad(
            CatalogCard(
              padding: const EdgeInsets.all(CustomerShape.screenPadding),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  heading(l10n.productInfo, first: true),
                  for (final (name, value) in infoRows)
                    Padding(
                      padding: const EdgeInsets.only(bottom: JivoSpacing.md),
                      child: MergeSemantics(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              name,
                              style: theme.textTheme.labelMedium?.copyWith(
                                color: cc.inkSecondary,
                              ),
                            ),
                            Text(
                              value,
                              style: TextStyle(
                                color: cc.ink,
                                fontWeight: FontWeight.w500,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  if (nutrition != null) _NutritionTableView(table: nutrition),
                ],
              ),
            ),
          ),
        ],
        if (product.similar.isNotEmpty) ...[
          gap,
          Padding(
            padding: const EdgeInsets.fromLTRB(
              CustomerShape.screenPadding,
              0,
              CustomerShape.screenPadding,
              JivoSpacing.md,
            ),
            child: Semantics(
              header: true,
              child: Text(
                l10n.similarProducts,
                style: catalogHeadingStyle(context),
              ),
            ),
          ),
          ProductRail(items: product.similar),
        ],
      ],
    );
  }
}

/// The nutrition table as printed on the label: a heading row of columns,
/// then one row per nutrient (sub-rows indented).
class _NutritionTableView extends StatelessWidget {
  const _NutritionTableView({required this.table});

  final NutritionTable table;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    Widget cell(String text, {bool bold = false, double indent = 0}) => Padding(
      padding: EdgeInsets.fromLTRB(
        JivoSpacing.sm + indent,
        JivoSpacing.sm,
        JivoSpacing.sm,
        JivoSpacing.sm,
      ),
      child: Text(
        text,
        style: bold ? const TextStyle(fontWeight: FontWeight.w600) : null,
      ),
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SizedBox(height: JivoSpacing.sm),
        Text(
          AppLocalizations.of(context).nutritionInfo,
          style: theme.textTheme.labelLarge,
        ),
        const SizedBox(height: JivoSpacing.xs),
        Table(
          border: TableBorder.all(
            color: context.customerColors.mintTint,
            borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
          ),
          columnWidths: const {0: FlexColumnWidth(1.4)},
          children: [
            TableRow(
              children: [
                cell(''),
                for (final column in table.columns) cell(column, bold: true),
              ],
            ),
            for (final row in table.rows)
              TableRow(
                children: [
                  cell(row.name, indent: row.isSubRow ? JivoSpacing.lg : 0),
                  for (var i = 0; i < table.columns.length; i++)
                    cell(i < row.values.length ? row.values[i] : ''),
                ],
              ),
          ],
        ),
      ],
    );
  }
}

/// Swipeable images with page dots; tap opens a zoomable full-screen view.
class _Gallery extends StatefulWidget {
  const _Gallery({required this.urls, super.key});

  final List<String> urls;

  @override
  State<_Gallery> createState() => _GalleryState();
}

class _GalleryState extends State<_Gallery> {
  int _page = 0;

  void _openZoom(int index) {
    final urls = widget.urls;
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        fullscreenDialog: true,
        builder: (context) =>
            _ZoomView(urls: urls.isEmpty ? const [null] : urls, initial: index),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final urls = widget.urls.isEmpty ? const <String?>[null] : widget.urls;
    final scheme = Theme.of(context).colorScheme;
    final cc = context.customerColors;
    return Column(
      children: [
        Container(
          height: 280,
          decoration: catalogCardDecoration(context)
              .copyWith(color: cc.imageWell),
          clipBehavior: Clip.antiAlias,
          child: PageView.builder(
            itemCount: urls.length,
            onPageChanged: (page) => setState(() => _page = page),
            itemBuilder: (context, i) => Semantics(
              button: true,
              label: l10n.galleryImage(i + 1, urls.length),
              child: GestureDetector(
                key: ValueKey('gallery-$i'),
                onTap: () => _openZoom(i),
                child: ColoredBox(
                  color: context.customerColors.imageWell,
                  child: Padding(
                    padding: const EdgeInsets.all(JivoSpacing.gutter),
                    child: ProductImage(url: urls[i], onWell: true),
                  ),
                ),
              ),
            ),
          ),
        ),
        if (urls.length > 1)
          ExcludeSemantics(
            child: Padding(
              padding: const EdgeInsets.only(top: JivoSpacing.sm),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  for (var i = 0; i < urls.length; i++)
                    AnimatedContainer(
                      duration: const Duration(milliseconds: 200),
                      margin: const EdgeInsets.all(3),
                      width: i == _page ? 18 : 8,
                      height: 8,
                      decoration: BoxDecoration(
                        borderRadius: BorderRadius.circular(4),
                        color: i == _page
                            ? cc.brandGreen
                            : scheme.outlineVariant,
                      ),
                    ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}

class _ZoomView extends StatefulWidget {
  const _ZoomView({required this.urls, required this.initial});

  final List<String?> urls;
  final int initial;

  @override
  State<_ZoomView> createState() => _ZoomViewState();
}

class _ZoomViewState extends State<_ZoomView> {
  late final _controller = PageController(initialPage: widget.initial);

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(),
    body: PageView.builder(
      controller: _controller,
      itemCount: widget.urls.length,
      itemBuilder: (context, i) => InteractiveViewer(
        key: ValueKey('zoom-$i'),
        maxScale: 4,
        child: Center(
          child: AspectRatio(
            aspectRatio: 1,
            child: ProductImage(url: widget.urls[i]),
          ),
        ),
      ),
    ),
  );
}
