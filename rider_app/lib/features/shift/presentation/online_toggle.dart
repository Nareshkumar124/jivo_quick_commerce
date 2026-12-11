import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/routes.dart';
import '../../../app/theme.dart';
import '../../../l10n/app_localizations.dart';
import '../../auth/presentation/rider_account_controller.dart';
import '../../location/domain/location_service_client.dart';
import '../../permissions/domain/permission_gate.dart';
import '../../permissions/presentation/permissions_gate_controller.dart';
import '../../cash/presentation/deposit_cash_banner.dart';
import '../../task/domain/task_rules.dart';
import '../../task/domain/task_status.dart';
import '../../task/presentation/task_flow_controller.dart';
import '../../task/presentation/task_providers.dart';
import '../../../shared/widgets/rider_ui.dart';
import '../domain/today_summary.dart';
import 'connection_providers.dart';
import 'home_providers.dart';
import 'shift_controller.dart';
import '../../../shared/errors/rider_error_text.dart';

// Rider home widgets, to `design/screens/rider/home.md` (UX audit RD-01)
// with the `rider.tokens.json` colours (RD-05).

/// The localised persistent "You're online" notification (04 §2.3).
OnlineNotificationText onlineNotificationText(AppLocalizations l10n) =>
    OnlineNotificationText(
      title: l10n.onlineNotificationTitle,
      body: l10n.onlineNotificationText,
      channelName: l10n.onlineChannelName,
      channelDescription: l10n.onlineChannelDescription,
    );

/// Goes online with a haptic on success (home spec §2).
Future<void> goOnlineFromHome(WidgetRef ref, AppLocalizations l10n) async {
  final ok = await ref
      .read(shiftControllerProvider.notifier)
      .goOnline(onlineNotificationText(l10n));
  if (ok) {
    unawaited(HapticFeedback.mediumImpact());
    ref.invalidate(todaySummaryProvider);
  }
}

Future<void> goOfflineFromHome(WidgetRef ref) async {
  final ok = await ref.read(shiftControllerProvider.notifier).goOffline();
  if (ok) {
    unawaited(HapticFeedback.mediumImpact());
    ref.invalidate(todaySummaryProvider);
  }
}

// ------------------------------------------------------------- §3 status

/// The status card (§3): the state always in words; the dot is decoration.
class ShiftStatusCard extends ConsumerWidget {
  const ShiftStatusCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final colors = RiderColors.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(shiftControllerProvider);
    final summary = ref.watch(todaySummaryProvider).value;
    final controller = ref.read(shiftControllerProvider.notifier);

    if (!state.synced) {
      return Container(
        key: const Key('shift-card-loading'),
        height: 96,
        decoration: colors.heroDecoration(),
      );
    }

    final online = state.isOnline || state.phase == ShiftPhase.goingOffline;
    final byOps = !online && state.problem == ShiftProblem.endedByOps;
    final autoOffline =
        !online && (state.problem == ShiftProblem.autoOffline || byOps);
    final prepaidOnly =
        online && (state.prepaidOnly || (summary?.limitReached ?? false));
    // RA-10: online, but offers can't reach the phone.
    final noConnection =
        state.isOnline && ref.watch(riderConnectionLostProvider);
    final store = summary?.homeStoreName;

    // Redesign: a deep-green hero card; the attention states keep the cream
    // COD look so their meaning stays (RD-05).
    final BoxDecoration decoration;
    final Widget leading;
    final String title;
    final String body;
    var onDark = true;
    if (autoOffline) {
      onDark = false;
      decoration = colors.codDecoration(radius: RiderShape.cardRadius);
      leading = RiderIconWell(
        icon: Icons.location_off,
        background: colors.cream,
        foreground: colors.codBorder,
      );
      title = l10n.shiftAutoOfflineTitle;
      body = byOps ? l10n.shiftEndedByOpsBody : l10n.shiftAutoOfflineBody;
    } else if (noConnection) {
      onDark = false;
      decoration = colors.codDecoration(radius: RiderShape.cardRadius);
      leading = RiderIconWell(
        icon: Icons.wifi_off,
        background: colors.cream,
        foreground: colors.codBorder,
      );
      title = l10n.shiftOnlineNoInternetTitle;
      body = l10n.shiftOnlineNoInternetBody;
    } else if (prepaidOnly) {
      onDark = false;
      decoration = colors.codDecoration(radius: RiderShape.cardRadius);
      leading = RiderIconWell(
        icon: Icons.two_wheeler,
        background: colors.cream,
        foreground: colors.codBorder,
      );
      title = l10n.shiftOnlinePrepaidTitle;
      body = l10n.shiftOnlinePrepaidBody;
    } else if (online) {
      decoration = colors.heroDecoration();
      leading = RiderIconWell(
        icon: Icons.two_wheeler,
        background: colors.mint,
        foreground: colors.brandGreen,
      );
      title = l10n.shiftOnlineTitle;
      body = store == null
          ? l10n.shiftOnlineBody
          : l10n.shiftOnlineBodyStore(store);
    } else {
      decoration = colors.heroDecoration();
      leading = RiderIconWell(
        icon: Icons.power_settings_new,
        background: Colors.white.withValues(alpha: 0.14),
        foreground: Colors.white,
      );
      title = l10n.shiftOfflineTitle;
      body = l10n.shiftOfflineBody;
    }
    final titleColor = onDark ? Colors.white : colors.textPrimary;
    final bodyColor = onDark ? colors.onDeepMuted : colors.textPrimary;

    return Container(
      key: const Key('shift-card'),
      padding: const EdgeInsets.all(RiderShape.screenPadding),
      decoration: decoration,
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          leading,
          const SizedBox(width: 14),
          Expanded(
            child: Semantics(
              liveRegion: true,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      if (onDark) ...[
                        ExcludeSemantics(
                          child: _Dot(
                            color: online
                                ? const Color(0xFF6EE7A0)
                                : colors.onDeepMuted,
                            filled: online,
                          ),
                        ),
                        const SizedBox(width: 8),
                      ],
                      Expanded(
                        child: Text(
                          title,
                          key: const Key('shift-status'),
                          style: theme.textTheme.titleLarge?.copyWith(
                            color: titleColor,
                            fontSize: 20,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Text(
                    body,
                    key: const Key('shift-status-body'),
                    // RA-13: 3 lines before the ellipsis (large text,
                    // Hindi); the full text stays in the semantics.
                    semanticsLabel: body,
                    maxLines: autoOffline || noConnection ? null : 3,
                    overflow: autoOffline || noConnection
                        ? null
                        : TextOverflow.ellipsis,
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: bodyColor,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
            ),
          ),
          if (autoOffline)
            IconButton(
              key: const Key('shift-auto-offline-close'),
              tooltip: l10n.dismiss,
              onPressed: controller.dismissProblem,
              icon: const Icon(Icons.close),
            ),
        ],
      ),
    );
  }
}

class _Dot extends StatelessWidget {
  const _Dot({required this.color, required this.filled});

  final Color color;
  final bool filled;

  @override
  Widget build(BuildContext context) => Container(
    width: 12,
    height: 12,
    decoration: BoxDecoration(
      shape: BoxShape.circle,
      color: filled ? color : null,
      border: Border.all(color: color, width: 2),
    ),
  );
}

// -------------------------------------------------------------- §4 guard

enum HomeGuard {
  notActive,

  /// `DOCUMENTS_NOT_APPROVED`: a document needs a new upload.
  documents,
  permissions,
  gps,
  tooFar,
  taskActive,
  network,

  /// Anything else that went wrong (service did not start, an unexpected
  /// server refusal): same card, "Try again".
  other,
}

/// Which guard card the shift state calls for (§4), or null.
HomeGuard? homeGuardOf(ShiftState state) {
  final problem = state.problem;
  final code = state.error?.code;
  final reason = ShiftRefusal.of(state.error);
  return switch (problem) {
    null || ShiftProblem.autoOffline || ShiftProblem.endedByOps => null,
    ShiftProblem.permissionsMissing when state.missingStep == GateStep.gps =>
      HomeGuard.gps,
    ShiftProblem.permissionsMissing => HomeGuard.permissions,
    ShiftProblem.locationUnavailable => HomeGuard.gps,
    ShiftProblem.taskActive => HomeGuard.taskActive,
    ShiftProblem.server when reason == ShiftRefusal.riderNotActive =>
      HomeGuard.notActive,
    ShiftProblem.server when reason == ShiftRefusal.documentsNotApproved =>
      HomeGuard.documents,
    ShiftProblem.server
        when reason == ShiftRefusal.tooFarFromStore ||
            code == ApiErrorCode.outsideGeofence =>
      HomeGuard.tooFar,
    ShiftProblem.server when code == ApiErrorCode.permissionDenied =>
      HomeGuard.notActive,
    ShiftProblem.server || ShiftProblem.endNotConfirmed
        when code == ApiErrorCode.network || code == ApiErrorCode.timeout =>
      HomeGuard.network,
    ShiftProblem.endNotConfirmed => HomeGuard.network,
    ShiftProblem.server || ShiftProblem.serviceFailed => HomeGuard.other,
  };
}

/// Guards that disable "Go online" until fixed (§2). The permission guards
/// clear themselves when the rider comes back from Settings with the gate
/// passing.
bool guardBlocksGoingOnline(HomeGuard? guard) =>
    guard == HomeGuard.notActive ||
    guard == HomeGuard.documents ||
    guard == HomeGuard.permissions ||
    guard == HomeGuard.gps;

class GuardCard extends ConsumerStatefulWidget {
  const GuardCard({super.key});

  @override
  ConsumerState<GuardCard> createState() => _GuardCardState();
}

class _GuardCardState extends ConsumerState<GuardCard> {
  /// Brings the whole card (not only its button) into view below the app
  /// bar when it appears or changes, e.g. after a refused "Go online" on a
  /// scrolled home (device test 2026-11-17). A card already in view stays
  /// where it is.
  void _revealAfterLayout() {
    WidgetsBinding.instance.addPostFrameCallback((_) => unawaited(_reveal()));
  }

  Future<void> _reveal() async {
    // Bottom edge first (a card below the fold), then the top edge, so a
    // card taller than the viewport shows its title.
    for (final policy in const [
      ScrollPositionAlignmentPolicy.keepVisibleAtEnd,
      ScrollPositionAlignmentPolicy.keepVisibleAtStart,
    ]) {
      if (!mounted) return;
      final box = context.findRenderObject();
      if (box is! RenderBox || !box.hasSize || box.size.isEmpty) return;
      await Scrollable.ensureVisible(
        context,
        duration: const Duration(milliseconds: 150),
        alignmentPolicy: policy,
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    ref.listen(shiftControllerProvider.select(homeGuardOf), (previous, next) {
      if (next != null && next != previous) _revealAfterLayout();
    });
    final state = ref.watch(shiftControllerProvider);
    final guard = homeGuardOf(state);
    if (guard == null) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final colors = RiderColors.of(context);
    final theme = Theme.of(context);
    final controller = ref.read(shiftControllerProvider.notifier);
    final summary = ref.watch(todaySummaryProvider).value;
    final store = summary?.homeStoreName ?? l10n.homeYourStore;
    final error = state.error;

    final (IconData icon, String title, String? body) = switch (guard) {
      HomeGuard.notActive => (
        Icons.badge,
        l10n.guardNotActiveTitle,
        l10n.guardNotActiveBody,
      ),
      HomeGuard.documents => (
        Icons.description,
        l10n.guardDocumentsTitle,
        l10n.guardDocumentsBody,
      ),
      HomeGuard.permissions => (
        Icons.location_disabled,
        l10n.guardPermissionsTitle,
        l10n.guardPermissionsBody,
      ),
      HomeGuard.gps => (Icons.gps_off, l10n.guardGpsTitle, l10n.guardGpsBody),
      HomeGuard.tooFar => (
        Icons.wrong_location,
        l10n.guardTooFarTitle,
        _tooFarBody(l10n, error, store),
      ),
      HomeGuard.taskActive => (
        Icons.two_wheeler,
        l10n.guardTaskActiveTitle,
        null,
      ),
      HomeGuard.network => (
        Icons.wifi_off,
        l10n.guardNetworkTitle,
        l10n.guardNetworkBody,
      ),
      HomeGuard.other => (
        Icons.error_outline,
        state.problem == ShiftProblem.serviceFailed
            ? l10n.shiftServiceFailed
            : (error == null
                  ? l10n.shiftServerError
                  : riderApiErrorMessage(context, error)),
        null,
      ),
    };

    final storeLocation = summary?.homeStoreLocation;
    final (String? label, VoidCallback? action) = switch (guard) {
      HomeGuard.notActive => (
        l10n.shiftSeeStatus,
        () => ref.read(riderAccountControllerProvider.notifier).load(),
      ),
      HomeGuard.documents => (
        l10n.guardDocumentsAction,
        () => context.push(Routes.profileDocuments),
      ),
      HomeGuard.permissions => (
        l10n.shiftFixPermissions,
        () => context.push(Routes.permissions),
      ),
      HomeGuard.gps => (
        l10n.guardGpsAction,
        () => ref
            .read(permissionsGateControllerProvider.notifier)
            .fix(const GateItem(GateStep.gps, done: false)),
      ),
      HomeGuard.tooFar =>
        storeLocation == null
            ? (null, null)
            : (
                l10n.guardNavigateToStore,
                () => ref
                    .read(navigationLauncherProvider)
                    .navigateTo(storeLocation, label: store),
              ),
      HomeGuard.taskActive => (
        l10n.currentTaskContinueOrder,
        () => context.go(Routes.task),
      ),
      HomeGuard.network => (
        l10n.retry,
        state.endPending
            ? controller.retryEnd
            : () => goOnlineFromHome(ref, l10n),
      ),
      // RA-12: "Try again" really tries again (it used to only hide the
      // card); the close button dismisses.
      HomeGuard.other => (
        l10n.retry,
        state.busy
            ? null
            : state.isOnline
            ? () => goOfflineFromHome(ref)
            : () => goOnlineFromHome(ref, l10n),
      ),
    };

    return Semantics(
      liveRegion: true,
      child: Padding(
        padding: const EdgeInsets.only(top: 12),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(RiderShape.cardRadius),
          child: Container(
            key: const Key('shift-problem'),
            decoration: colors.cardDecoration().copyWith(
              border: Border.all(
                color: colors.danger,
                width: RiderColors.borderWidth,
              ),
            ),
            padding: const EdgeInsets.all(RiderShape.screenPadding),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    RiderIconWell(
                      icon: icon,
                      background: colors.peach,
                      foreground: colors.danger,
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            title,
                            key: const Key('shift-problem-text'),
                            style: theme.textTheme.titleMedium?.copyWith(
                              color: colors.textPrimary,
                            ),
                          ),
                          if (body != null) ...[
                            const SizedBox(height: 4),
                            Text(
                              body,
                              key: const Key('shift-problem-body'),
                              style: theme.textTheme.bodyLarge?.copyWith(
                                color: colors.textPrimary,
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),
                    if (guard == HomeGuard.other)
                      IconButton(
                        key: const Key('shift-problem-close'),
                        tooltip: l10n.dismiss,
                        constraints: const BoxConstraints(
                          minWidth: 48,
                          minHeight: 48,
                        ),
                        onPressed: controller.dismissProblem,
                        icon: const Icon(Icons.close),
                      ),
                  ],
                ),
                if (label != null) ...[
                  const SizedBox(height: 12),
                  FilledButton(
                    key: const Key('shift-problem-action'),
                    onPressed: action,
                    child: Text(label),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }

  static String _tooFarBody(
    AppLocalizations l10n,
    ApiError? error,
    String store,
  ) {
    final distance = error?.details['distance_m'];
    final radius = error?.details['radius_m'];
    if (distance is num && radius is num) {
      return l10n.guardTooFarBody(formatKm(distance), store, formatKm(radius));
    }
    return l10n.guardTooFarBodyNoDistance(store);
  }
}

// ------------------------------------------------------- §2 online control

/// The bottom-pinned online control (§2): one full-width 72 dp button,
/// never a `Switch`.
class OnlineControl extends ConsumerWidget {
  const OnlineControl({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final colors = RiderColors.of(context);
    final state = ref.watch(shiftControllerProvider);
    const minimumSize = Size.fromHeight(kRiderOnlineControlHeight);
    const label = TextStyle(
      fontFamily: riderFontFamily,
      fontSize: 22,
      fontWeight: FontWeight.w800,
    );
    // Redesign: the control sits on the deep-green bottom bar. "Go online"
    // is the yellow key action; "Go offline" a white outline on the green.
    final shape = RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(RiderShape.buttonRadius),
    );

    Widget spinner(Color color) => SizedBox.square(
      dimension: 24,
      child: CircularProgressIndicator(strokeWidth: 3, color: color),
    );

    if (!state.synced) {
      return Container(
        key: const Key('shift-toggle-loading'),
        height: kRiderOnlineControlHeight,
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: 0.14),
          borderRadius: BorderRadius.circular(RiderShape.buttonRadius),
        ),
      );
    }

    if (state.phase == ShiftPhase.online ||
        state.phase == ShiftPhase.goingOffline) {
      final busy = state.phase == ShiftPhase.goingOffline;
      return OutlinedButton.icon(
        key: const Key('shift-toggle'),
        style: OutlinedButton.styleFrom(
          minimumSize: minimumSize,
          textStyle: label,
          shape: shape,
          backgroundColor: Colors.transparent,
          foregroundColor: Colors.white,
          disabledForegroundColor: colors.onDeepMuted,
          side: const BorderSide(
            color: Colors.white,
            width: RiderColors.borderWidth,
          ),
        ),
        onPressed: busy ? null : () => goOfflineFromHome(ref),
        icon: busy
            ? spinner(Colors.white)
            : const Icon(Icons.power_off, size: 28),
        label: Text(busy ? l10n.shiftGoingOffline : l10n.shiftGoOffline),
      );
    }

    final busy = state.phase == ShiftPhase.goingOnline;
    final guard = homeGuardOf(state);
    final blocked = guardBlocksGoingOnline(guard);
    final button = FilledButton.icon(
      key: const Key('shift-toggle'),
      style: FilledButton.styleFrom(
        minimumSize: minimumSize,
        textStyle: label,
        shape: shape,
        backgroundColor: colors.yellow,
        foregroundColor: colors.onYellow,
        // Busy keeps the yellow; blocked is a dim white-on-green slab.
        disabledBackgroundColor: busy
            ? colors.yellow
            : Colors.white.withValues(alpha: 0.16),
        disabledForegroundColor: busy ? colors.onYellow : colors.onDeepMuted,
      ),
      onPressed: busy || blocked ? null : () => goOnlineFromHome(ref, l10n),
      icon: busy
          ? spinner(colors.onYellow)
          : const Icon(Icons.power_settings_new, size: 28),
      label: Text(busy ? l10n.shiftGoingOnline : l10n.shiftGoOnline),
    );
    return blocked
        ? Semantics(hint: l10n.guardBlockedHint, child: button)
        : button;
  }
}

// ---------------------------------------------------- §7 current task card

/// Replaces the online control while a task is active (§7).
class CurrentTaskCard extends ConsumerWidget {
  const CurrentTaskCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final task = ref.watch(taskFlowControllerProvider).task;
    if (task == null) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final colors = RiderColors.of(context);
    final theme = Theme.of(context);
    final step = switch (task.status) {
      TaskStatus.assigned => l10n.taskStepGoToStore,
      TaskStatus.atStore => l10n.taskStepPickup,
      TaskStatus.pickedUp => l10n.taskStepGoToCustomer,
      TaskStatus.atCustomer => l10n.taskStepDeliver,
      TaskStatus.failed || TaskStatus.returning => l10n.taskStepReturn,
      _ => l10n.taskStepOther,
    };
    final locality = task.dropLocality;
    final stepLine = locality == null ? step : '$step · $locality';
    final cod = task.isCod;
    final amount = CodRules.amountText(task);
    final chip = switch (CodRules.forTask(task)) {
      Collection.cash => l10n.chipCodAmount(amount!),
      Collection.nothing => l10n.chipPrepaid,
      Collection.payLater => l10n.chipPayLater,
      Collection.checkWithSupport when cod && !task.payLater => l10n.chipCod,
      Collection.checkWithSupport => l10n.chipPaymentUnknown,
    };

    return Semantics(
      label: l10n.currentTaskSemantics(task.orderNumber, step),
      container: true,
      child: Container(
        key: const Key('current-task-card'),
        padding: const EdgeInsets.all(16),
        decoration: colors.cardDecoration(),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                RiderIconWell(
                  icon: Icons.two_wheeler,
                  background: colors.mint,
                  foreground: colors.brandGreen,
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(
                    l10n.taskOrderNumber(task.orderNumber),
                    style: theme.textTheme.titleMedium?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                Container(
                  key: const Key('current-task-payment'),
                  padding: const EdgeInsets.symmetric(
                    horizontal: 12,
                    vertical: 6,
                  ),
                  decoration: cod
                      ? colors.codDecoration(radius: 999)
                      : BoxDecoration(
                          color: colors.mint,
                          borderRadius: BorderRadius.circular(999),
                        ),
                  child: Text(
                    chip,
                    style: TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: colors.textPrimary,
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Text(
              stepLine,
              key: const Key('current-task-step'),
              style: theme.textTheme.bodyMedium?.copyWith(
                color: colors.textSecondary,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 14),
            FilledButton.icon(
              key: const Key('current-task-continue'),
              style: FilledButton.styleFrom(
                backgroundColor: colors.yellow,
                foregroundColor: colors.onYellow,
              ),
              onPressed: () => context.go(Routes.task),
              icon: const Icon(Icons.arrow_forward),
              label: Text(l10n.currentTaskContinue),
            ),
          ],
        ),
      ),
    );
  }
}

// ---------------------------------------------------------- §5 today tiles

/// Today: delivered, earned, online time, cash in hand (§5). Server values
/// only; an unknown value is "–", never 0.
class TodaySummaryTiles extends ConsumerWidget {
  const TodaySummaryTiles({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final async = ref.watch(todaySummaryProvider);
    final failed = async.hasError && !async.hasValue;
    final loading = async.isLoading && !async.hasValue;
    final summary = async.value;

    String? money(String? amount) => formatRupeeAmount(amount);
    final colors = RiderColors.of(context);
    final tiles = [
      _TileData(
        key: 'today-delivered',
        icon: Icons.check_circle,
        tint: colors.mint,
        ink: colors.mintInk,
        label: l10n.todayDelivered,
        value: summary?.deliveredCount?.toString(),
      ),
      _TileData(
        key: 'today-earned',
        icon: Icons.currency_rupee,
        tint: colors.cream,
        ink: colors.creamInk,
        label: l10n.todayEarned,
        value: money(summary?.earnedToday),
        route: Routes.earnings,
        semanticsOpens: l10n.todayOpensEarnings,
      ),
      _TileData(
        key: 'today-online',
        icon: Icons.schedule,
        tint: colors.aqua,
        ink: colors.aquaInk,
        label: l10n.todayOnline,
        value: summary?.onlineSeconds == null
            ? null
            : formatOnlineTime(summary!.onlineSeconds!),
      ),
      _TileData(
        key: 'today-cash',
        icon: Icons.payments,
        tint: colors.peach,
        ink: colors.peachInk,
        label: l10n.todayCash,
        value: money(summary?.cashInHand),
        route: Routes.cash,
        semanticsOpens: l10n.todayOpensCash,
      ),
    ];

    final singleColumn = MediaQuery.textScalerOf(context).scale(1) > 1.5;
    Widget tile(_TileData data) => _Tile(data: data, loading: loading);
    final grid = singleColumn
        ? Column(children: [for (final t in tiles) tile(t)])
        : Column(
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(child: tile(tiles[0])),
                  Expanded(child: tile(tiles[1])),
                ],
              ),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(child: tile(tiles[2])),
                  Expanded(child: tile(tiles[3])),
                ],
              ),
            ],
          );

    return Column(
      key: const Key('today-summary'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        RiderSectionTitle(
          l10n.todayTitle,
          trailing: failed
              ? TextButton(
                  key: const Key('today-retry'),
                  onPressed: () => ref.invalidate(todaySummaryProvider),
                  child: Text(l10n.retry),
                )
              : null,
        ),
        grid,
      ],
    );
  }
}

class _TileData {
  const _TileData({
    required this.key,
    required this.icon,
    required this.tint,
    required this.ink,
    required this.label,
    required this.value,
    this.route,
    this.semanticsOpens,
  });

  final String key;
  final IconData icon;
  final Color tint;
  final Color ink;
  final String label;
  final String? value;
  final String? route;
  final String? semanticsOpens;
}

class _Tile extends StatelessWidget {
  const _Tile({required this.data, required this.loading});

  final _TileData data;
  final bool loading;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final colors = RiderColors.of(context);
    final value = data.value;
    final shown = loading ? '' : (value ?? '–');
    final semanticValue = loading ? '' : (value ?? l10n.todayNotAvailable);
    final route = data.route;
    final content = Padding(
      padding: const EdgeInsets.all(14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          RiderIconWell(
            icon: data.icon,
            background: data.tint,
            foreground: data.ink,
            size: 40,
            iconSize: 22,
          ),
          const SizedBox(height: 10),
          Text(
            data.label,
            style: TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.w600,
              color: colors.textSecondary,
            ),
          ),
          const SizedBox(height: 2),
          Text(
            shown,
            key: Key('${data.key}-value'),
            style: TextStyle(
              fontSize: 24,
              fontWeight: FontWeight.w800,
              color: colors.textPrimary,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ],
      ),
    );
    return Padding(
      padding: const EdgeInsets.all(5),
      child: Semantics(
        label: data.semanticsOpens == null
            ? '${data.label} $semanticValue'
            : '${data.label} $semanticValue, ${data.semanticsOpens}',
        button: route != null,
        excludeSemantics: true,
        child: Material(
          key: Key(data.key),
          color: colors.card,
          elevation: 2,
          shadowColor: colors.greenShadow,
          borderRadius: BorderRadius.circular(RiderShape.cardRadius),
          child: InkWell(
            borderRadius: BorderRadius.circular(RiderShape.cardRadius),
            onTap: route == null ? null : () => context.push(route),
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 88),
              child: content,
            ),
          ),
        ),
      ),
    );
  }
}

// ------------------------------------------------------ §6 deposit banner

/// "Deposit cash" when the server sends `deposit_required` (§6, DL-61 b):
/// at the limit, or after a COD order was skipped because it would have
/// taken cash in hand over the limit. The cash limit never blocks going
/// online (04 §2.3): prepaid orders only.
class CashLimitBanner extends ConsumerWidget {
  const CashLimitBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final summary = ref.watch(todaySummaryProvider).value;
    if (summary == null || !summary.depositRequired) {
      return const SizedBox.shrink();
    }
    return DepositCashBanner(
      limitReached: summary.limitReached,
      cashLimit: summary.cashLimit,
      margin: const EdgeInsets.only(top: 8),
    );
  }
}

/// The home app bar title: "Hi, Ravi" (first word, 16 characters max), or
/// "Jivo Rider" without a name (§9).
String homeGreeting(AppLocalizations l10n, String? fullName) {
  final first = (fullName ?? '').trim().split(RegExp(r'\s+')).first;
  if (first.isEmpty) return l10n.appTitle;
  final short = first.length > 16 ? '${first.substring(0, 16)}…' : first;
  return l10n.homeGreeting(short);
}
