import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/widgets/product_image.dart';
import '../../../shared/widgets/skeletons.dart';
import '../../../shared/widgets/state_views.dart';
import '../../analytics/domain/funnel_event.dart';
import '../../analytics/presentation/funnel_tracking.dart';
import '../../cart/presentation/cart_bar.dart';
import '../../location/presentation/delivery_controller.dart';
import '../../location/presentation/store_closed_banner.dart';
import '../domain/catalog_models.dart';
import 'catalog_controllers.dart';
import 'widgets/catalog_style.dart';
import 'widgets/paged_product_grid.dart';

String sortLabel(AppLocalizations l10n, ProductSort sort) => switch (sort) {
  ProductSort.relevance => l10n.sortRelevance,
  ProductSort.priceLowToHigh => l10n.sortPriceLowHigh,
  ProductSort.priceHighToLow => l10n.sortPriceHighLow,
  ProductSort.discount => l10n.sortDiscount,
};

/// A category's products (`03 §2.6`): a left rail of sub-categories and a
/// product grid with sort and infinite scroll.
class ProductListScreen extends ConsumerStatefulWidget {
  const ProductListScreen({required this.slug, this.sub, super.key});

  /// The category (top-level or sub-category) from the route.
  final String slug;

  /// The preselected sub-category.
  final String? sub;

  @override
  ConsumerState<ProductListScreen> createState() => _ProductListScreenState();
}

class _ProductListScreenState extends ConsumerState<ProductListScreen> {
  String? _selected;
  bool _selectionInitialised = false;
  ProductSort _sort = ProductSort.relevance;

  Future<void> _chooseSort() async {
    final l10n = AppLocalizations.of(context);
    final choice = await showModalBottomSheet<ProductSort>(
      context: context,
      showDragHandle: true,
      builder: (context) => SafeArea(
        child: RadioGroup<ProductSort>(
          groupValue: _sort,
          onChanged: (value) => Navigator.pop(context, value),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: JivoSpacing.gutter,
                ),
                child: Semantics(
                  header: true,
                  child: Text(
                    l10n.sortBy,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
              ),
              for (final option in ProductSort.values)
                RadioListTile<ProductSort>(
                  value: option,
                  title: Text(sortLabel(l10n, option)),
                ),
            ],
          ),
        ),
      ),
    );
    if (choice != null && choice != _sort) setState(() => _sort = choice);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final tree = ref.watch(categoriesProvider);
    final store = ref.watch(deliveryProvider.select((s) => s.store));
    final found = tree.value == null
        ? null
        : findCategory(tree.value!, widget.slug);
    final top = found?.top;
    if (found != null && !_selectionInitialised) {
      _selectionInitialised = true;
      _selected = widget.sub ?? found.child?.slug;
      // Logged after this frame: never a side effect inside build.
      final categoryId = (found.child ?? found.top).id;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        trackWidgetEvent(ref, FunnelEvent.categoryView, {
          'category_id': categoryId,
        });
      });
    }

    final cc = context.customerColors;
    return Scaffold(
      backgroundColor: cc.pageBackground,
      appBar: catalogAppBar(
        context,
        title: Text(top?.name ?? ''),
        actions: [
          CatalogSearchAction(
            tooltip: l10n.searchFieldHint,
            onPressed: () => context.push(Routes.search),
          ),
        ],
      ),
      bottomNavigationBar: const CartBar(),
      body: switch (tree) {
        AsyncError(:final error) when tree.value == null => ErrorRetryView(
          error: error,
          onRetry: () => ref.invalidate(categoriesProvider),
        ),
        AsyncData() when top == null => EmptyView(message: l10n.productsEmpty),
        AsyncData() => Builder(
          builder: (context) {
            final category = top!;
            final grid = Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(
                    CustomerShape.screenPadding,
                    JivoSpacing.sm,
                    CustomerShape.screenPadding,
                    0,
                  ),
                  child: TextButton.icon(
                    key: const Key('sort-button'),
                    style: TextButton.styleFrom(
                      backgroundColor: cc.cardSurface,
                      foregroundColor: cc.brandGreen,
                      minimumSize: const Size(0, CustomerShape.minTap),
                      padding: const EdgeInsets.symmetric(horizontal: 16),
                      shape: StadiumBorder(
                        side: BorderSide(color: cc.mintTint),
                      ),
                      textStyle: const TextStyle(
                        fontWeight: FontWeight.w700,
                        fontFamily: customerFontFamily,
                      ),
                    ),
                    onPressed: _chooseSort,
                    icon: const Icon(Icons.swap_vert_rounded, size: 20),
                    label: Text(l10n.sortButton(sortLabel(l10n, _sort))),
                  ),
                ),
                Expanded(
                  child: PagedProductGrid(
                    query: CategoryQuery(_selected ?? category.slug, _sort),
                    emptyMessage: l10n.productsEmpty,
                  ),
                ),
              ],
            );
            void select(String? slug) => setState(() => _selected = slug);
            // From 1.5x text the rail would fit a few characters per line:
            // a row of chips under the app bar instead, and the grid takes
            // the full width (CA-14).
            final chips =
                MediaQuery.textScalerOf(context).scale(14) / 14 >=
                singleColumnTextScale;
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (store != null && !store.isOpen)
                  StoreClosedBanner(store: store),
                if (chips)
                  _SubCategoryChips(
                    category: category,
                    selected: _selected,
                    onSelected: select,
                  ),
                Expanded(
                  child: chips
                      ? grid
                      : Row(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            _SubCategoryRail(
                              category: category,
                              selected: _selected,
                              onSelected: select,
                            ),
                            Expanded(child: grid),
                          ],
                        ),
                ),
              ],
            );
          },
        ),
        _ => const ProductGridSkeleton(),
      },
    );
  }
}

/// The text scale from which the product list drops the side rail for a
/// chip row and the grid becomes one column (`customer.textScale.
/// singleColumnFrom`).
const singleColumnTextScale = 1.5;

List<({String? slug, String label, String? image})> _subCategoryEntries(
  AppLocalizations l10n,
  ProductCategory category,
) => [
  (slug: null, label: l10n.allInCategory, image: category.imageUrl),
  for (final child in category.children)
    (slug: child.slug, label: child.name, image: child.imageUrl),
];

/// The sub-categories as a horizontal row of chips, for large text (CA-14).
class _SubCategoryChips extends StatelessWidget {
  const _SubCategoryChips({
    required this.category,
    required this.selected,
    required this.onSelected,
  });

  final ProductCategory category;
  final String? selected;
  final ValueChanged<String?> onSelected;

  @override
  Widget build(BuildContext context) {
    final entries = _subCategoryEntries(AppLocalizations.of(context), category);
    return SingleChildScrollView(
      key: const Key('sub-category-chips'),
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(
        horizontal: CustomerShape.screenPadding,
        vertical: JivoSpacing.xs,
      ),
      child: Row(
        children: [
          for (final entry in entries)
            Padding(
              padding: const EdgeInsets.only(right: JivoSpacing.sm),
              child: ChoiceChip(
                key: ValueKey('rail-${entry.slug ?? 'all'}'),
                shape: const StadiumBorder(),
                materialTapTargetSize: MaterialTapTargetSize.padded,
                selected: entry.slug == selected,
                showCheckmark: true,
                label: Text(entry.label),
                onSelected: (_) => onSelected(entry.slug),
              ),
            ),
        ],
      ),
    );
  }
}

class _SubCategoryRail extends StatelessWidget {
  const _SubCategoryRail({
    required this.category,
    required this.selected,
    required this.onSelected,
  });

  static const width = 80.0;

  final ProductCategory category;
  final String? selected;
  final ValueChanged<String?> onSelected;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final entries = _subCategoryEntries(l10n, category);
    return Container(
      width: width,
      decoration: BoxDecoration(
        color: cc.cardSurface,
        borderRadius: const BorderRadius.only(
          topRight: Radius.circular(CustomerShape.cardRadius),
        ),
        boxShadow: [
          BoxShadow(
            color: cc.greenShadow,
            blurRadius: 12,
            offset: const Offset(2, 0),
          ),
        ],
      ),
      child: ListView.builder(
        padding: const EdgeInsets.symmetric(vertical: JivoSpacing.sm),
        itemCount: entries.length,
        itemBuilder: (context, i) {
          final entry = entries[i];
          final isSelected = entry.slug == selected;
          return Semantics(
            selected: isSelected,
            button: true,
            child: InkWell(
              key: ValueKey('rail-${entry.slug ?? 'all'}'),
              onTap: () => onSelected(entry.slug),
              child: Container(
                constraints: const BoxConstraints(minHeight: 48),
                padding: const EdgeInsets.symmetric(
                  vertical: JivoSpacing.sm,
                  horizontal: JivoSpacing.xs,
                ),
                decoration: BoxDecoration(
                  border: Border(
                    right: BorderSide(
                      color: isSelected ? cc.brandGreen : Colors.transparent,
                      width: 3,
                    ),
                  ),
                ),
                child: Column(
                  children: [
                    Container(
                      width: 52,
                      height: 52,
                      padding: const EdgeInsets.all(5),
                      decoration: BoxDecoration(
                        color: isSelected
                            ? cc.mintTint
                            : catalogTint(context, i),
                        borderRadius: BorderRadius.circular(16),
                        border: isSelected
                            ? Border.all(color: cc.brandGreen, width: 1.5)
                            : null,
                      ),
                      child: ProductImage(
                        url: entry.image,
                        icon: Icons.category_outlined,
                      ),
                    ),
                    const SizedBox(height: JivoSpacing.xs),
                    Text(
                      entry.label,
                      textAlign: TextAlign.center,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      // 12 sp minimum for the rail labels (CA-14).
                      style: theme.textTheme.labelMedium?.copyWith(
                        color: isSelected ? cc.brandGreen : cc.inkSecondary,
                        fontWeight: isSelected
                            ? FontWeight.w800
                            : FontWeight.w600,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}
