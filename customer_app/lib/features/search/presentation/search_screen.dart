import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../cart/presentation/cart_bar.dart';
import '../../catalog/domain/catalog_models.dart';
import '../../catalog/presentation/catalog_controllers.dart';
import '../../catalog/presentation/widgets/catalog_style.dart';
import '../../catalog/presentation/widgets/paged_product_grid.dart';
import 'search_controller.dart';

/// Search (`03 §2.7`): debounced suggestions while typing, recent searches
/// (on this device) and trending searches, then a results grid.
class SearchScreen extends ConsumerStatefulWidget {
  const SearchScreen({super.key});

  @override
  ConsumerState<SearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends ConsumerState<SearchScreen> {
  final _field = TextEditingController();

  @override
  void dispose() {
    _field.dispose();
    super.dispose();
  }

  void _submit(String query) {
    if (query.trim().isEmpty) return;
    _field.value = TextEditingValue(
      text: query,
      selection: TextSelection.collapsed(offset: query.length),
    );
    FocusManager.instance.primaryFocus?.unfocus();
    ref.read(searchControllerProvider.notifier).submit(query);
  }

  void _clear() {
    _field.clear();
    ref.read(searchControllerProvider.notifier).onChanged('');
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(searchControllerProvider);
    final submitted = state.submitted;

    final cc = context.customerColors;
    final pill = OutlineInputBorder(
      borderRadius: BorderRadius.circular(JivoRadii.pill),
      borderSide: BorderSide(color: cc.mintTint),
    );
    return Scaffold(
      backgroundColor: cc.pageBackground,
      appBar: catalogAppBar(
        context,
        titleSpacing: 0,
        title: Padding(
          padding: const EdgeInsets.only(right: JivoSpacing.sm),
          child: TextField(
            key: const Key('search-field'),
            controller: _field,
            autofocus: true,
            textInputAction: TextInputAction.search,
            style: TextStyle(
              color: cc.ink,
              fontSize: 16,
              fontWeight: FontWeight.w500,
            ),
            decoration: InputDecoration(
              hintText: l10n.searchFieldHint,
              hintStyle: TextStyle(color: cc.inkMuted),
              filled: true,
              fillColor: cc.cardSurface,
              isDense: true,
              contentPadding: const EdgeInsets.symmetric(
                horizontal: 16,
                vertical: 12,
              ),
              prefixIcon: ExcludeSemantics(
                child: Icon(Icons.search_rounded, color: cc.brandGreen),
              ),
              border: pill,
              enabledBorder: pill,
              focusedBorder: pill.copyWith(
                borderSide: BorderSide(color: cc.brandGreen, width: 1.5),
              ),
              suffixIcon: state.text.isNotEmpty
                  ? IconButton(
                      tooltip: l10n.clearSearch,
                      icon: const Icon(Icons.close_rounded),
                      onPressed: _clear,
                    )
                  : null,
            ),
            onChanged: ref.read(searchControllerProvider.notifier).onChanged,
            onSubmitted: _submit,
          ),
        ),
      ),
      bottomNavigationBar: const CartBar(),
      body: submitted != null
          ? PagedProductGrid(
              query: SearchQuery(submitted),
              emptyMessage: l10n.noResults(submitted),
              emptyAction: _NoResultsHint(onSelected: _submit),
            )
          : state.text.trim().isEmpty
          ? _Discover(onSelected: _submit)
          : _Suggestions(
              state: state,
              onSubmit: _submit,
              onRetry: ref
                  .read(searchControllerProvider.notifier)
                  .retrySuggestions,
            ),
    );
  }
}

/// Recent and trending searches, shown before typing.
class _Discover extends ConsumerWidget {
  const _Discover({required this.onSelected});

  final ValueChanged<String> onSelected;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final cc = context.customerColors;
    final recent = ref.watch(recentSearchesProvider);
    final trending = ref.watch(trendingSearchesProvider);

    Widget heading(String text, {Widget? trailing}) => Row(
      children: [
        Expanded(
          child: Semantics(
            header: true,
            child: Text(text, style: catalogHeadingStyle(context)),
          ),
        ),
        ?trailing,
      ],
    );

    Widget chip({
      required IconData icon,
      required Color tint,
      required String label,
      required VoidCallback onPressed,
    }) => ActionChip(
      avatar: Icon(icon, size: 18, color: cc.brandGreen),
      label: Text(label),
      labelStyle: TextStyle(color: cc.ink, fontWeight: FontWeight.w600),
      backgroundColor: tint,
      side: BorderSide.none,
      shape: const StadiumBorder(),
      materialTapTargetSize: MaterialTapTargetSize.padded,
      onPressed: onPressed,
    );

    return ListView(
      padding: const EdgeInsets.all(CustomerShape.screenPadding),
      children: [
        if (recent.isNotEmpty) ...[
          heading(
            l10n.recentSearches,
            trailing: TextButton(
              key: const Key('clear-recent'),
              onPressed: ref.read(recentSearchesProvider.notifier).clear,
              child: Text(l10n.clearRecentSearches),
            ),
          ),
          Wrap(
            spacing: JivoSpacing.sm,
            runSpacing: JivoSpacing.sm,
            children: [
              for (final query in recent)
                chip(
                  icon: Icons.history_rounded,
                  tint: cc.cardSurface,
                  label: query,
                  onPressed: () => onSelected(query),
                ),
            ],
          ),
          const SizedBox(height: CustomerShape.sectionGap),
        ],
        heading(l10n.trendingSearches),
        const SizedBox(height: JivoSpacing.sm),
        switch (trending) {
          AsyncData(:final value) => Wrap(
            spacing: JivoSpacing.sm,
            runSpacing: JivoSpacing.sm,
            children: [
              for (final (i, trend) in value.indexed)
                chip(
                  icon: Icons.trending_up_rounded,
                  tint: catalogTint(context, i),
                  label: trend.text,
                  onPressed: () => onSelected(trend.query),
                ),
            ],
          ),
          AsyncError() => Align(
            alignment: Alignment.centerLeft,
            child: TextButton.icon(
              onPressed: () => ref.invalidate(trendingSearchesProvider),
              icon: const Icon(Icons.refresh),
              label: Text(l10n.retry),
            ),
          ),
          _ => const LinearProgressIndicator(),
        },
      ],
    );
  }
}

class _Suggestions extends StatelessWidget {
  const _Suggestions({
    required this.state,
    required this.onSubmit,
    required this.onRetry,
  });

  final SearchState state;
  final ValueChanged<String> onSubmit;
  final VoidCallback onRetry;

  /// Products and categories open directly; keywords run the search.
  void _open(BuildContext context, SearchSuggestion suggestion) {
    final slug = suggestion.slug;
    switch (suggestion.type) {
      case SuggestionType.product when slug != null:
        context.push(Routes.product(slug));
      case SuggestionType.category when slug != null:
        context.push(Routes.category(slug));
      case _:
        onSubmit(suggestion.query);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final cc = context.customerColors;
    final query = state.text.trim();
    Widget well(IconData icon) => Container(
      width: 40,
      height: 40,
      decoration: BoxDecoration(
        color: cc.mintTint,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Icon(icon, size: 20, color: cc.brandGreen),
    );
    final searchFor = ListTile(
      key: const Key('search-for'),
      leading: well(Icons.search_rounded),
      title: Text(
        query,
        style: TextStyle(color: cc.ink, fontWeight: FontWeight.w700),
      ),
      onTap: () => onSubmit(query),
    );
    Widget list(List<Widget> children) => ListView(
      padding: const EdgeInsets.all(CustomerShape.screenPadding),
      children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
          child: DecoratedBox(
            decoration: catalogCardDecoration(context),
            child: Material(
              type: MaterialType.transparency,
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: JivoSpacing.sm),
                child: Column(children: children),
              ),
            ),
          ),
        ),
      ],
    );
    return switch (state.suggestions) {
      AsyncData(:final value) => list([
        searchFor,
        for (final suggestion in value)
          ListTile(
            leading: well(switch (suggestion.type) {
              SuggestionType.product => Icons.shopping_basket_outlined,
              SuggestionType.category => Icons.category_outlined,
              SuggestionType.keyword => Icons.north_west_rounded,
            }),
            title: Text(suggestion.text, style: TextStyle(color: cc.ink)),
            onTap: () => _open(context, suggestion),
          ),
      ]),
      AsyncError() => list([
        searchFor,
        ListTile(
          title: Text(
            l10n.suggestionsFailed,
            style: TextStyle(color: cc.inkSecondary),
          ),
          trailing: TextButton(onPressed: onRetry, child: Text(l10n.retry)),
        ),
      ]),
      AsyncLoading() => list([const LinearProgressIndicator(), searchFor]),
      null => list([searchFor]),
    };
  }
}

/// Trending searches as suggestions when a search found nothing.
class _NoResultsHint extends ConsumerWidget {
  const _NoResultsHint({required this.onSelected});

  final ValueChanged<String> onSelected;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final trending = ref.watch(trendingSearchesProvider).value ?? const [];
    if (trending.isEmpty) return const SizedBox.shrink();
    return Column(
      children: [
        Text(AppLocalizations.of(context).noResultsTry),
        const SizedBox(height: JivoSpacing.sm),
        Wrap(
          alignment: WrapAlignment.center,
          spacing: JivoSpacing.sm,
          runSpacing: JivoSpacing.sm,
          children: [
            for (final trend in trending)
              ActionChip(
                label: Text(trend.text),
                shape: const StadiumBorder(),
                backgroundColor: context.customerColors.cardSurface,
                side: BorderSide(color: context.customerColors.mintTint),
                onPressed: () => onSelected(trend.query),
              ),
          ],
        ),
      ],
    );
  }
}
