import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/launch_state.dart';
import '../../../app/providers.dart';
import '../../../app/redirect.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/widgets/skeletons.dart';
import '../../../shared/widgets/state_views.dart';
import '../../auth/presentation/auth_flow.dart';
import '../../catalog/domain/catalog_models.dart';
import '../../catalog/presentation/catalog_controllers.dart';
import '../../location/presentation/coming_soon_banner.dart';
import '../../location/presentation/delivery_controller.dart';
import '../../location/presentation/location_options.dart';
import '../../location/presentation/store_closed_banner.dart';
import '../../orders/presentation/active_order_card.dart'
    show activeOrdersProvider;
import '../../orders/presentation/pending_payment.dart';
import '../../../app/theme.dart';
import 'banner_carousel.dart';
import 'home_all_products.dart';
import 'home_header.dart';
import 'home_live_order_card.dart';
import 'home_product_card.dart';
import 'home_sections.dart';

/// Home (`03 §2.5`, home v3 2026-12-02): the deep-green header (address,
/// notifications, account, headline with the ETA, search), the live order
/// card over its edge, all products (size chips, a featured card and a
/// short grid with "See all"), quick actions, "Your usual", the
/// refer-a-friend banner, the server's banners and collection rails and the
/// trust strip. Texts can be set in the admin (`config/app` `home`). Pull to refresh
/// reloads home and re-checks serviceability.
class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final notice = ref.read(pendingNoticeProvider.notifier).take();
      if (notice == AppNotice.deletionCancelled) {
        showMessage(
          context,
          AppLocalizations.of(context).deletionCancelledNotice,
        );
      }
    });
  }

  Future<void> _refresh() async {
    unawaited(ref.read(pendingPaymentProvider.notifier).check());
    await ref.read(deliveryProvider.notifier).refresh();
    ref.invalidate(homeFeedProvider);
    try {
      await ref.read(homeFeedProvider.future);
    } catch (_) {
      // Shown by the error state.
    }
  }

  @override
  Widget build(BuildContext context) {
    final delivery = ref.watch(deliveryProvider);
    // CA-03: a failed pull-to-refresh keeps the feed and says so. Only with
    // a store: listening starts the feed, and there is none to load without.
    if (delivery.store != null) {
      ref.listen(homeFeedProvider, (previous, next) {
        if (isFailedRefresh(previous, next) &&
            next.value?.store?.id == ref.read(currentStoreIdProvider)) {
          showRefreshFailed(context, () => ref.invalidate(homeFeedProvider));
        }
      });
    }
    // The feed carries the store's live status; until it loads, the
    // serviceability check's.
    final store = delivery.store == null
        ? null
        : ref.watch(homeFeedProvider).value?.store ?? delivery.store;
    return Scaffold(
      key: const Key('home-screen'),
      backgroundColor: context.customerColors.pageBackground,
      // No top SafeArea: the header paints behind the status bar and adds
      // the top inset itself.
      body: SafeArea(
        top: false,
        child: RefreshIndicator(
          onRefresh: _refresh,
          child: CustomScrollView(
            slivers: [
              SliverToBoxAdapter(child: _HeaderAndOrder(delivery: delivery)),
              const SliverToBoxAdapter(child: _UpdatePrompt()),
              const SliverToBoxAdapter(child: PendingPaymentBanner()),
              if (store != null && !store.isOpen)
                SliverToBoxAdapter(
                  child: Padding(
                    padding: const EdgeInsets.only(top: JivoSpacing.md),
                    child: StoreClosedBanner(store: store),
                  ),
                ),
              ..._content(context, delivery),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _content(BuildContext context, DeliveryState delivery) {
    final l10n = AppLocalizations.of(context);
    Widget fill(Widget child) =>
        SliverFillRemaining(hasScrollBody: false, child: child);

    if (delivery.location == null) {
      return [
        fill(
          EmptyView(
            message: l10n.homeNeedsLocation,
            icon: Icons.location_on_outlined,
            action: FilledButton(
              onPressed: () => context.push(Routes.location),
              child: Text(l10n.selectLocation),
            ),
          ),
        ),
      ];
    }
    final serviceability = delivery.serviceability;
    if (serviceability == null) {
      final error = delivery.error;
      return [
        if (error != null)
          fill(
            ErrorRetryView(
              error: error,
              onRetry: ref.read(deliveryProvider.notifier).refresh,
            ),
          )
        else
          const SliverFillRemaining(child: HomeSkeleton()),
      ];
    }
    if (!serviceability.serviceable) {
      // "We're coming to your area soon!" and Change location.
      return [
        fill(
          Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(JivoSpacing.gutter),
              child: Column(
                key: const Key('home-not-serviceable'),
                mainAxisSize: MainAxisSize.min,
                children: [
                  ComingSoonBanner(message: serviceability.message),
                  const SizedBox(height: JivoSpacing.xl),
                  FilledButton(
                    onPressed: () => showAddressSwitcher(context),
                    child: Text(l10n.changeLocation),
                  ),
                ],
              ),
            ),
          ),
        ),
      ];
    }

    return switch (ref.watch(homeFeedProvider)) {
      AsyncData(:final value) when value.isEmpty => [
        fill(EmptyView(message: l10n.homeEmpty)),
      ],
      AsyncData(:final value) => _sections(context, value),
      // A failed refresh of this store's feed keeps it on screen (CA-03).
      // Another store's feed (a failed reload after a store change) never
      // stays: its prices and stock are not this store's.
      AsyncError(:final value?)
          when delivery.storeId != null &&
              value.store?.id == delivery.storeId =>
        value.isEmpty
            ? [fill(EmptyView(message: l10n.homeEmpty))]
            : _sections(context, value),
      AsyncError(:final error) => [
        fill(
          ErrorRetryView(
            error: error,
            onRetry: () => ref.invalidate(homeFeedProvider),
          ),
        ),
      ],
      _ => [const SliverFillRemaining(child: HomeSkeleton())],
    };
  }

  List<Widget> _sections(BuildContext context, HomeFeed feed) {
    final eta = ref.watch(deliveryProvider).serviceability?.etaMinutes;
    // Products first (user request 2026-12-02). Home shows a short list
    // (featured + [homeGridLimit]) with "See all", so everything under it
    // stays in reach.
    return [
      const HomeAllProducts(),
      const SliverToBoxAdapter(child: HomeQuickActions()),
      if (feed.buyAgain.isNotEmpty)
        SliverToBoxAdapter(
          child: HomeYourUsualCard(product: feed.buyAgain.first),
        ),
      // No built-in "Refer a friend" card: the owner promotes referrals with
      // an admin banner instead (2026-12-07). HomeReferBanner stays for reuse.
      if (feed.banners.isNotEmpty)
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.only(top: JivoSpacing.lg),
            child: BannerCarousel(banners: feed.banners),
          ),
        ),
      // No "Shop by category" row: the user hid it (2026-11-25). The
      // Categories route stays. To bring it back, show
      // HomeSectionHeader(title: l10n.homeCategories) and
      // HomeCategoryRow(categories: feed.categories) here.
      for (final collection in feed.collections)
        if (collection.items.isNotEmpty) ...[
          SliverToBoxAdapter(
            child: HomeSectionHeader(
              title: collection.name,
              onSeeAll: collection.hasMore
                  ? () => context.push(Routes.collection(collection.slug))
                  : null,
            ),
          ),
          SliverToBoxAdapter(child: HomeProductRail(items: collection.items)),
        ],
      // "Previously bought" is now the "Your usual" card (its first item);
      // the Order again tab lists them all.
      SliverToBoxAdapter(child: HomeTrustStrip(etaMinutes: eta)),
    ];
  }
}

/// The header, and the live order card over its bottom edge when an order
/// is in progress: the card's top part sits on a strip of header green.
class _HeaderAndOrder extends ConsumerWidget {
  const _HeaderAndOrder({required this.delivery});

  final DeliveryState delivery;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final hasOrder = ref.watch(activeOrdersProvider).isNotEmpty;
    if (!hasOrder) return HomeHeader(delivery: delivery);
    final cc = context.customerColors;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        HomeHeader(delivery: delivery, bottomPadding: JivoSpacing.lg),
        Stack(
          children: [
            Positioned(
              top: 0,
              left: 0,
              right: 0,
              height: 72,
              child: ColoredBox(color: cc.deepGreen),
            ),
            const Padding(
              padding: EdgeInsets.symmetric(
                horizontal: CustomerShape.screenPadding,
              ),
              child: HomeLiveOrderCard(),
            ),
          ],
        ),
      ],
    );
  }
}

/// The dismissible "newer version" prompt (Phase 1, `03 §2.1`).
class _UpdatePrompt extends ConsumerWidget {
  const _UpdatePrompt();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // LaunchState is a ChangeNotifier behind a plain Provider.
    final launch = ref.watch(launchStateProvider);
    return ListenableBuilder(
      listenable: launch,
      builder: (context, _) {
        if (!launch.showUpdatePrompt) return const SizedBox.shrink();
        final l10n = AppLocalizations.of(context);
        final storeUrl = launch.config?.storeUrl;
        return Padding(
          padding: const EdgeInsets.symmetric(
            horizontal: JivoSpacing.gutter,
            vertical: JivoSpacing.sm,
          ),
          child: Card(
            child: Padding(
              padding: const EdgeInsets.all(JivoSpacing.lg),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(l10n.updateAvailable),
                  Wrap(
                    alignment: WrapAlignment.end,
                    children: [
                      TextButton(
                        onPressed: launch.dismissUpdatePrompt,
                        child: Text(l10n.later),
                      ),
                      if (storeUrl != null)
                        TextButton(
                          onPressed: () =>
                              ref.read(urlOpenerProvider).open(storeUrl),
                          child: Text(l10n.updateNow),
                        ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}
