import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_api/jivo_api.dart' show RiderStatusEnum;
import 'package:jivo_core/jivo_core.dart' show Flavor;

import '../../../app/env.dart';
import '../../../app/providers.dart';
import '../../../app/routes.dart';
import '../../../app/theme.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/widgets/dev_tools_button.dart';
import '../../../shared/widgets/offline_banner.dart';
import '../../../shared/widgets/rider_ui.dart';
import '../../auth/domain/rider_account.dart';
import '../../auth/presentation/logout_button.dart';
import '../../auth/presentation/rider_account_controller.dart';
import '../../notifications/presentation/inbox_providers.dart';
import '../../notifications/presentation/inbox_screen.dart';
import '../../task/data/fake_task_backend.dart';
import '../../task/presentation/task_flow_controller.dart';
import '../../task/presentation/task_providers.dart';
import 'connection_providers.dart';
import 'home_map.dart';
import 'home_providers.dart';
import 'online_toggle.dart';
import 'shift_controller.dart';

/// Home for `ACTIVE` riders (04 §2.3, screen 8), to
/// `design/screens/rider/home.md` (UX audit RD-01): status card, guard card,
/// deposit banner, today tiles and the records, with the 72 dp online
/// control (or the current-task card) pinned at the bottom.
///
/// Every flavor runs the rider API (dev-only gates removed 2026-11-16).
/// Until the account is an ACTIVE rider the Phase 1 placeholder shows.
class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final env = ref.watch(appEnvProvider);
    final theme = Theme.of(context);
    final work = ref.watch(riderWorkActiveProvider);

    // Dev and staging name the build; prod (Play) shows only the app
    // version, which support asks for (Play launch, 2026-11-28).
    final buildLabel = Text(
      env.flavor == Flavor.prod
          ? l10n.homeVersionLabel(ref.watch(clientInfoProvider).appVersion)
          : l10n.homeBuildLabel(env.flavor.name),
      key: const Key('home-flavor'),
      textAlign: TextAlign.center,
      style: theme.textTheme.bodySmall?.copyWith(
        color: RiderColors.of(context).textMuted,
      ),
    );

    if (!work) {
      return Scaffold(
        appBar: AppBar(
          title: Text(l10n.appTitle),
          actions: const [LogoutButton()],
        ),
        body: SafeArea(
          child: ListView(
            key: const Key('home-list'),
            padding: const EdgeInsets.all(RiderShape.screenPadding),
            children: [
              buildLabel,
              const SizedBox(height: 12),
              RiderCard(
                child: Column(
                  children: [
                    RiderIconWell(
                      icon: Icons.delivery_dining,
                      background: RiderColors.of(context).mint,
                      foreground: RiderColors.of(context).brandGreen,
                      size: 112,
                      iconSize: 72,
                    ),
                    const SizedBox(height: 20),
                    Text(
                      l10n.homePlaceholderBody,
                      textAlign: TextAlign.center,
                      style: theme.textTheme.bodyLarge,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: RiderShape.sectionGap),
              const _RecordsMenu(),
              const _SupportMenu(),
              const DevToolsButton(),
            ],
          ),
        ),
      );
    }

    final account = ref.watch(riderAccountControllerProvider);
    final name = account is AccountLoaded ? account.user.name : null;
    final hasTask = ref.watch(
      taskFlowControllerProvider.select((s) => s.task != null),
    );
    final connectionLost = ref.watch(riderConnectionLostProvider);

    Future<void> refresh() async {
      ref
        ..invalidate(todaySummaryProvider)
        ..invalidate(inboxUnreadCountProvider);
      await Future.wait([
        ref.read(shiftControllerProvider.notifier).sync(),
        ref.read(todaySummaryProvider.future).then((_) {}, onError: (_) {}),
      ]);
    }

    return Scaffold(
      appBar: AppBar(
        title: Text(
          homeGreeting(l10n, name),
          key: const Key('home-greeting'),
          overflow: TextOverflow.ellipsis,
        ),
        actions: [
          const InboxBellButton(),
          IconButton(
            key: const Key('home-appbar-profile'),
            tooltip: l10n.profileTitle,
            iconSize: 28,
            constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
            onPressed: () => context.push(Routes.profile),
            icon: const Icon(Icons.person),
          ),
          // RA-11: logout lives in Profile (with a confirmation).
        ],
      ),
      body: SafeArea(
        bottom: false,
        child: Column(
          children: [
            // RA-10, home spec §8: the rider stays online; orders can't
            // reach the phone until the connection is back.
            if (connectionLost)
              OfflineBanner(
                key: const Key('home-offline-banner'),
                message: l10n.homeOfflineBanner,
              ),
            Expanded(
              child: RefreshIndicator(
                onRefresh: refresh,
                child: SingleChildScrollView(
                  key: const Key('home-list'),
                  physics: const AlwaysScrollableScrollPhysics(),
                  padding: const EdgeInsets.fromLTRB(
                    RiderShape.screenPadding,
                    16,
                    RiderShape.screenPadding,
                    RiderShape.sectionGap,
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const ShiftStatusCard(),
                      const HomeAreaMap(),
                      const GuardCard(),
                      const CashLimitBanner(),
                      const SizedBox(height: RiderShape.sectionGap),
                      const TodaySummaryTiles(),
                      const SizedBox(height: RiderShape.sectionGap),
                      const _RecordsMenu(),
                      const _DevOfferButtons(),
                      const DevToolsButton(),
                      const SizedBox(height: 8),
                      buildLabel,
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
      // Redesign: the deep-green bottom action bar.
      bottomNavigationBar: RiderBottomActionBar(
        child: ConstrainedBox(
          constraints: BoxConstraints(
            maxHeight: MediaQuery.sizeOf(context).height * 0.4,
          ),
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(
              RiderShape.screenPadding,
              16,
              RiderShape.screenPadding,
              16,
            ),
            child: hasTask ? const CurrentTaskCard() : const OnlineControl(),
          ),
        ),
      ),
    );
  }
}

/// Dev flavor with the fake only: dispatch offers an order (prepaid or COD),
/// to walk through the offer and delivery screens on a phone.
class _DevOfferButtons extends ConsumerWidget {
  const _DevOfferButtons();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final repository = ref.watch(offerRepositoryProvider);
    if (!ref.watch(appEnvProvider).showDevTools ||
        !ref.watch(riderWorkActiveProvider) ||
        repository is! FakeTaskBackend) {
      return const SizedBox.shrink();
    }
    final l10n = AppLocalizations.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Row(
        children: [
          Expanded(
            child: OutlinedButton(
              key: const Key('dev-offer-prepaid'),
              onPressed: () => repository.simulateOffer(),
              child: Text(l10n.devOfferPrepaid),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: OutlinedButton(
              key: const Key('dev-offer-cod'),
              onPressed: () => repository.simulateOffer(cod: true),
              child: Text(l10n.devOfferCod),
            ),
          ),
        ],
      ),
    );
  }
}

/// The placeholder home's links that work in every flavor: help and
/// support (tickets, FAQs, legal pages) and My rating. ACTIVE riders only.
class _SupportMenu extends ConsumerWidget {
  const _SupportMenu();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final account = ref.watch(riderAccountControllerProvider);
    if (account is! AccountLoaded ||
        account.riderStatus != RiderStatusEnum.ACTIVE) {
      return const SizedBox.shrink();
    }
    final l10n = AppLocalizations.of(context);
    Widget item(String key, IconData icon, String label, String route) =>
        _menuItem(context, key, icon, label, route);
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: RiderCard(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            item('home-help', Icons.support_agent, l10n.helpTitle, Routes.help),
            item('home-rating', Icons.star, l10n.ratingTitle, Routes.rating),
          ],
        ),
      ),
    );
  }
}

/// The rider's own records (screens 15–18), every flavor.
class _RecordsMenu extends ConsumerWidget {
  const _RecordsMenu();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (!ref.watch(riderWorkActiveProvider)) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    Widget item(String key, IconData icon, String label, String route) =>
        _menuItem(context, key, icon, label, route);
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: RiderCard(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            item(
              'home-earnings',
              Icons.account_balance_wallet,
              l10n.earningsTitle,
              Routes.earnings,
            ),
            item('home-cash', Icons.payments, l10n.cashTitle, Routes.cash),
            item(
              'home-history',
              Icons.history,
              l10n.historyTitle,
              Routes.history,
            ),
            item(
              'home-payouts',
              Icons.receipt_long,
              l10n.payoutsTitle,
              Routes.payouts,
            ),
            item(
              'home-profile',
              Icons.person,
              l10n.profileTitle,
              Routes.profile,
            ),
            item('home-help', Icons.support_agent, l10n.helpTitle, Routes.help),
          ],
        ),
      ),
    );
  }
}

/// A home menu row: a tinted icon well, the label and a chevron (64 dp).
Widget _menuItem(
  BuildContext context,
  String key,
  IconData icon,
  String label,
  String route,
) {
  final colors = RiderColors.of(context);
  return ListTile(
    key: Key(key),
    minTileHeight: kRiderListRowMin,
    contentPadding: const EdgeInsets.symmetric(horizontal: 16),
    leading: RiderIconWell(
      icon: icon,
      background: colors.mint,
      foreground: colors.mintInk,
    ),
    title: Text(
      label,
      style: Theme.of(context).textTheme.titleMedium
          ?.copyWith(fontWeight: FontWeight.w700),
    ),
    trailing: Icon(Icons.chevron_right, color: colors.textSecondary),
    onTap: () => context.push(route),
  );
}
