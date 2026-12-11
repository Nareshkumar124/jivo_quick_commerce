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
import '../domain/catalog_models.dart';
import 'catalog_controllers.dart';
import 'widgets/catalog_style.dart';

/// The full category tree (`03 §2.6`): each top-level category with its
/// sub-categories. Tapping one opens the product list.
class CategoriesScreen extends ConsumerWidget {
  const CategoriesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final categories = ref.watch(categoriesProvider);
    ref.listen(categoriesProvider, (previous, next) {
      if (isFailedRefresh(previous, next)) {
        showRefreshFailed(context, () => ref.invalidate(categoriesProvider));
      }
    });
    // Also when a refresh failed: keep the tree on screen (CA-03).
    final tree = categories.value;
    return Scaffold(
      backgroundColor: context.customerColors.pageBackground,
      appBar: catalogAppBar(
        context,
        title: Text(l10n.tabCategories),
        actions: [
          CatalogSearchAction(
            tooltip: l10n.searchFieldHint,
            onPressed: () => context.push(Routes.search),
          ),
        ],
      ),
      body: switch (categories) {
        AsyncData(:final value) when value.isEmpty => EmptyView(
          message: l10n.categoriesEmpty,
        ),
        AsyncData() ||
        AsyncError() when tree != null && tree.isNotEmpty => RefreshIndicator(
          onRefresh: () =>
              refreshQuietly(ref.refresh(categoriesProvider.future)),
          // Built lazily: only the sections on screen are built.
          child: ListView.separated(
            padding: const EdgeInsets.fromLTRB(
              CustomerShape.screenPadding,
              JivoSpacing.sm,
              CustomerShape.screenPadding,
              CustomerShape.sectionGap,
            ),
            itemCount: tree.length,
            separatorBuilder: (_, _) =>
                const SizedBox(height: CustomerShape.sectionGap),
            itemBuilder: (context, i) => _CategorySection(category: tree[i]),
          ),
        ),
        AsyncError(:final error) => ErrorRetryView(
          error: error,
          onRetry: () => ref.invalidate(categoriesProvider),
        ),
        _ => const SkeletonSemantics(
          child: Padding(
            padding: EdgeInsets.all(CustomerShape.screenPadding),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                SkeletonBox(height: 18, width: 140),
                SizedBox(height: JivoSpacing.md),
                SkeletonBox(height: 96, width: double.infinity),
                SizedBox(height: CustomerShape.sectionGap),
                SkeletonBox(height: 18, width: 120),
                SizedBox(height: JivoSpacing.md),
                SkeletonBox(height: 96, width: double.infinity),
              ],
            ),
          ),
        ),
      },
    );
  }
}

class _CategorySection extends StatelessWidget {
  const _CategorySection({required this.category});

  final ProductCategory category;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final entries = [
      (
        label: l10n.allInCategory,
        sub: null as String?,
        image: category.imageUrl,
      ),
      for (final child in category.children)
        (label: child.name, sub: child.slug, image: child.imageUrl),
    ];
    return CatalogCard(
      padding: const EdgeInsets.fromLTRB(12, 16, 12, 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 4),
            child: Semantics(
              header: true,
              child: Text(category.name, style: catalogHeadingStyle(context)),
            ),
          ),
          const SizedBox(height: JivoSpacing.md),
          GridView.builder(
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            padding: EdgeInsets.zero,
            gridDelegate: SliverGridDelegateWithMaxCrossAxisExtent(
              maxCrossAxisExtent: 96,
              mainAxisExtent: categoryTileExtent(context),
              crossAxisSpacing: JivoSpacing.sm,
              mainAxisSpacing: JivoSpacing.sm,
            ),
            itemCount: entries.length,
            itemBuilder: (context, i) {
              final entry = entries[i];
              return CategoryTile(
                label: entry.label,
                imageUrl: entry.image,
                tint: catalogTint(context, i),
                onTap: () => context.push(
                  Routes.category(category.slug, sub: entry.sub),
                ),
              );
            },
          ),
        ],
      ),
    );
  }
}

/// The height a [CategoryTile] needs at the current text scale.
double categoryTileExtent(BuildContext context) {
  final scale = MediaQuery.textScalerOf(context).scale(12) / 12;
  return 64 + JivoSpacing.xs + 2 * JivoSpacing.xs + 34 * scale;
}

/// Image and name in a tinted well (home grid and the categories tab).
class CategoryTile extends StatelessWidget {
  const CategoryTile({
    required this.label,
    required this.onTap,
    this.imageUrl,
    this.tint,
    super.key,
  });

  final String label;
  final String? imageUrl;
  final VoidCallback onTap;

  /// The well colour; mint when null.
  final Color? tint;

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    final well = tint ?? cc.mintTint;
    return Semantics(
      button: true,
      child: InkWell(
        borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: JivoSpacing.xs),
          child: Column(
            children: [
              Container(
                height: 64,
                width: 64,
                decoration: BoxDecoration(
                  color: well,
                  borderRadius: BorderRadius.circular(18),
                ),
                clipBehavior: Clip.antiAlias,
                padding: const EdgeInsets.all(6),
                // Multiply with the well colour, so a photo's white
                // background disappears into the well (no white box).
                child: ColorFiltered(
                  colorFilter: ColorFilter.mode(well, BlendMode.multiply),
                  child: ProductImage(
                    url: imageUrl,
                    icon: Icons.category_outlined,
                  ),
                ),
              ),
              const SizedBox(height: JivoSpacing.xs),
              Text(
                label,
                maxLines: 2,
                textAlign: TextAlign.center,
                overflow: TextOverflow.ellipsis,
                style: Theme.of(context).textTheme.labelMedium?.copyWith(
                  color: cc.ink,
                  fontWeight: FontWeight.w600,
                  height: 1.2,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
