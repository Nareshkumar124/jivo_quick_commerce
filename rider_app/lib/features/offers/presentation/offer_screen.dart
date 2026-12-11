import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/providers.dart';
import '../../../app/theme.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/map/rider_map.dart';
import '../../../shared/widgets/primary_action_bar.dart';
import '../../shift/presentation/home_providers.dart';
import '../../task/domain/rider_task.dart';
import '../../task/domain/task_rules.dart';
import '../../task/presentation/task_providers.dart';
import '../../task/presentation/task_style.dart';
import '../../task/presentation/task_text.dart';
import '../domain/delivery_offer.dart';
import 'offer_controller.dart';

/// The incoming offer, full screen (04 §2.4, screen 9): store, drop
/// locality, distance, Prepaid / COD amount, estimated payout and the
/// countdown to the server's `expires_at`. Rings through the offer channel.
class OfferScreen extends ConsumerStatefulWidget {
  const OfferScreen({super.key});

  @override
  ConsumerState<OfferScreen> createState() => _OfferScreenState();
}

class _OfferScreenState extends ConsumerState<OfferScreen> {
  Timer? _ticker;
  int? _rangFor;
  int? _lastHapticSecond;

  /// The reject-reason sheet is open; it is closed when the offer ends
  /// (expired, taken, withdrawn) so no reject is sent for a dead offer.
  bool _sheetOpen = false;

  /// The last 10 s get the danger colour, the "s" unit and a haptic tick;
  /// the last 5 s also say "Expiring" (UX audit RD-04).
  static const urgentSeconds = 10;
  static const expiringSeconds = 5;

  /// How the current offer rings: in the app (screen in front) or through
  /// the notification (app hidden). Null before the first ring.
  bool? _rangInForeground;

  late final AppLifecycleListener _lifecycle;

  static bool get _appInFront {
    final lifecycle = WidgetsBinding.instance.lifecycleState;
    return lifecycle == null || lifecycle == AppLifecycleState.resumed;
  }

  @override
  void initState() {
    super.initState();
    // Hidden (home button, screen off): the notification takes over, with
    // its heads-up notification. Back in front: the app rings and
    // the heads-up goes, so it never covers this screen.
    _lifecycle = AppLifecycleListener(
      onHide: () => _ring(ref.read(offerControllerProvider), inFront: false),
      onResume: () => _ring(ref.read(offerControllerProvider), inFront: true),
    );
    _ticker = Timer.periodic(const Duration(seconds: 1), (_) {
      ref.read(offerControllerProvider.notifier).tick();
      _hapticTick();
      if (mounted) setState(() {});
    });
  }

  void _hapticTick() {
    final state = ref.read(offerControllerProvider);
    final countdown = state.countdown;
    if (state.phase != OfferPhase.showing || countdown == null) return;
    final seconds = countdown.secondsLeft(ref.read(clockProvider)());
    if (seconds > 0 &&
        seconds <= urgentSeconds &&
        seconds != _lastHapticSecond) {
      _lastHapticSecond = seconds;
      unawaited(HapticFeedback.selectionClick());
    }
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    _ticker?.cancel();
    super.dispose();
  }

  /// Rings once per offer, for the time it has left, and again only to
  /// switch between in-app and notification ringing.
  void _ring(OfferState state, {required bool inFront}) {
    if (!mounted) return;
    final offer = state.offer;
    final countdown = state.countdown;
    if (state.phase != OfferPhase.showing ||
        offer == null ||
        countdown == null ||
        (_rangFor == offer.id && _rangInForeground == inFront)) {
      return;
    }
    _rangFor = offer.id;
    _rangInForeground = inFront;
    final l10n = AppLocalizations.of(context);
    final alerter = ref.read(offerAlerterProvider);
    final title = l10n.offerAlertTitle;
    final body = l10n.offerAlertBody(offer.storeName, offer.dropLocality);
    // One ring call at a time, in order (review): a quick hide → resume
    // must not post the notification after the in-app ring removed it.
    // A step is skipped once a newer one superseded it, or the offer
    // stopped showing (accepted, rejected, expired: the controller stops
    // the alert itself).
    _ringQueue = _ringQueue
        .then((_) async {
          if (!mounted || _rangInForeground != inFront) return;
          final now = ref.read(offerControllerProvider);
          if (now.phase != OfferPhase.showing || now.offer?.id != offer.id) {
            return;
          }
          await alerter.ring(
            offer,
            title: title,
            body: body,
            timeout: countdown.remaining(ref.read(clockProvider)()),
            inForeground: inFront,
          );
        })
        .catchError((Object error) {
          debugPrint('OfferScreen.ring: ${error.runtimeType}');
        });
  }

  /// The ring calls, chained so they run one after another.
  Future<void> _ringQueue = Future.value();

  Future<void> _reject() async {
    final l10n = AppLocalizations.of(context);
    _sheetOpen = true;
    final reason = await showModalBottomSheet<_RejectChoice>(
      context: context,
      backgroundColor: TaskPalette.card,
      showDragHandle: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(
          top: Radius.circular(TaskRadius.card),
        ),
      ),
      builder: (sheet) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              title: Text(
                l10n.offerRejectTitle,
                style: const TextStyle(
                  fontSize: 20,
                  fontWeight: FontWeight.w800,
                  color: TaskPalette.text,
                ),
              ),
            ),
            for (final reason in OfferRejectReason.values)
              ListTile(
                key: Key('reject-${reason.wireValue}'),
                minTileHeight: 56,
                title: Text(_rejectReasonText(l10n, reason)),
                onTap: () => Navigator.of(sheet).pop(_RejectChoice(reason)),
              ),
            ListTile(
              key: const Key('reject-skip'),
              minTileHeight: 56,
              title: Text(l10n.offerRejectSkip),
              onTap: () => Navigator.of(sheet).pop(const _RejectChoice(null)),
            ),
          ],
        ),
      ),
    );
    _sheetOpen = false;
    if (reason == null || !mounted) return;
    if (ref.read(offerControllerProvider).phase != OfferPhase.showing) return;
    await ref
        .read(offerControllerProvider.notifier)
        .reject(reason: reason.reason);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(offerControllerProvider);
    ref.listen(offerControllerProvider.select((s) => s.phase), (_, phase) {
      if (_sheetOpen && phase != OfferPhase.showing) {
        _sheetOpen = false;
        Navigator.of(context).pop();
      }
    });
    _ring(state, inFront: _appInFront);
    final controller = ref.read(offerControllerProvider.notifier);
    final offer = state.offer;

    if (!state.isEnded && offer == null) {
      // Accepted or rejected: the router is leaving this screen. Never show
      // an end message here (it would read "Offer expired" while leaving).
      return const Scaffold(body: SizedBox.shrink());
    }
    if (state.isEnded || offer == null) {
      final (icon, title, body, tone) = switch (state.phase) {
        OfferPhase.taken => (
          Icons.directions_bike,
          l10n.offerTakenTitle,
          l10n.offerTakenBody,
          TaskEndTone.neutral,
        ),
        OfferPhase.withdrawn => (
          Icons.cancel_outlined,
          l10n.offerWithdrawnTitle,
          l10n.offerWithdrawnBody,
          TaskEndTone.danger,
        ),
        _ => (
          Icons.timer_off,
          l10n.offerExpiredTitle,
          l10n.offerExpiredBody,
          TaskEndTone.warning,
        ),
      };
      return TaskEndView(
        icon: icon,
        title: title,
        body: body,
        tone: tone,
        actions: [
          FilledButton(
            key: const Key('offer-ok'),
            onPressed: controller.acknowledge,
            child: Text(l10n.offerOk),
          ),
        ],
      );
    }

    final now = ref.read(clockProvider)();
    final seconds = state.countdown?.secondsLeft(now) ?? 0;
    final fraction =
        (state.countdown?.remaining(now).inMilliseconds ?? 0) /
        kOfferWindow.inMilliseconds;
    final accepting = state.phase == OfferPhase.accepting;
    final rejecting = state.phase == OfferPhase.rejecting;

    // What to collect (CodRules): COD shows the amount (or that it comes
    // after accepting); pay later and an unclear payment say so plainly.
    final collection = CodRules.collection(
      type: offer.paymentType,
      payLater: offer.payLater,
      codAmount: offer.codAmount,
    );
    final codAmountLater =
        collection == Collection.checkWithSupport &&
        offer.paymentType == PaymentType.cod &&
        !offer.payLater;
    final isCod = collection == Collection.cash || codAmountLater;
    final unclear = collection == Collection.checkWithSupport && !isCod;
    final paymentText = switch (collection) {
      Collection.cash => l10n.offerCod(formatRupeeAmount(offer.codAmount)!),
      Collection.nothing => l10n.offerPrepaid,
      Collection.payLater => l10n.payLaterNotice,
      Collection.checkWithSupport when codAmountLater =>
        l10n.offerCodAmountMissing,
      Collection.checkWithSupport => l10n.paymentCheckWithSupport,
    };
    final paymentColor = isCod
        ? TaskPalette.onYellow
        : unclear
        ? TaskPalette.dangerText
        : TaskPalette.deep;
    return PopScope(
      canPop: false,
      child: TaskThemed(
        yellowPrimary: true,
        child: Scaffold(
          body: ListView(
            padding: EdgeInsets.zero,
            children: [
              // Deep green hero: the title and the countdown.
              Container(
                decoration: const BoxDecoration(
                  color: TaskPalette.deep,
                  borderRadius: BorderRadius.vertical(
                    bottom: Radius.circular(28),
                  ),
                ),
                child: SafeArea(
                  bottom: false,
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(
                      TaskSpace.pad,
                      16,
                      TaskSpace.pad,
                      TaskSpace.section,
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Center(
                          child: TaskPill(
                            background: TaskPalette.yellow,
                            foreground: TaskPalette.onYellow,
                            // The store name lives once, in the detail
                            // card below (no duplicate in the header).
                            child: const Icon(
                              Icons.delivery_dining,
                              size: 22,
                              color: TaskPalette.onYellow,
                            ),
                          ),
                        ),
                        const SizedBox(height: 12),
                        Text(
                          l10n.offerTitle,
                          textAlign: TextAlign.center,
                          style: Theme.of(context).textTheme.headlineMedium
                              ?.copyWith(
                                color: Colors.white,
                                fontWeight: FontWeight.w800,
                              ),
                        ),
                        const SizedBox(height: 20),
                        _Countdown(seconds: seconds, fraction: fraction),
                      ],
                    ),
                  ),
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(
                  TaskSpace.pad,
                  TaskSpace.section,
                  TaskSpace.pad,
                  TaskSpace.section,
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 8,
                      ),
                      decoration: taskCardDecoration(),
                      child: Column(
                        children: [
                          _OfferRow(icon: Icons.store, text: offer.storeName),
                          _OfferRow(
                            key: const Key('offer-drop'),
                            icon: Icons.place,
                            badge: TaskPalette.peach,
                            text: l10n.offerDrop(
                              offer.dropLocality,
                              distanceText(l10n, offer.distanceKm),
                            ),
                          ),
                          if (offer.itemCount case final count?)
                            _OfferRow(
                              key: const Key('offer-items'),
                              icon: Icons.shopping_bag_outlined,
                              badge: TaskPalette.blue,
                              text: l10n.offerItemCount(count),
                            ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 12),
                    Container(
                      key: const Key('offer-payment'),
                      padding: const EdgeInsets.all(16),
                      decoration: isCod
                          ? taskCodDecoration()
                          : taskCardDecoration(
                              color: unclear
                                  ? TaskPalette.peach
                                  : TaskPalette.mint,
                              shadow: false,
                            ),
                      child: Row(
                        children: [
                          TaskIconBadge(
                            icon: switch (collection) {
                              Collection.payLater => Icons.money_off,
                              _ when unclear => Icons.support_agent,
                              _ => Icons.payments,
                            },
                            size: 48,
                            background: TaskPalette.card,
                            foreground: paymentColor,
                          ),
                          const SizedBox(width: 14),
                          Expanded(
                            child: Text(
                              paymentText,
                              style: Theme.of(context).textTheme.titleLarge
                                  ?.copyWith(
                                    fontSize: 22,
                                    fontWeight: FontWeight.w800,
                                    color: paymentColor,
                                  ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 12),
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 8,
                      ),
                      decoration: taskCardDecoration(),
                      child: _OfferRow(
                        icon: Icons.account_balance_wallet,
                        badge: TaskPalette.yellow,
                        badgeForeground: TaskPalette.onYellow,
                        bold: true,
                        text: l10n.offerPayout(
                          formatRupees(offer.estimatedPayout),
                        ),
                      ),
                    ),
                    const SizedBox(height: 12),
                    // The store pin is the home store (offers come only
                    // from it, `RiderProfile.home_store`). The offer has no
                    // store or drop coordinates, so no drop pin
                    // (api-requests gap).
                    RiderMapSection(
                      section: 'offer',
                      title: l10n.mapTitleOffer,
                      spec: (ref) {
                        final store = ref
                            .watch(todaySummaryProvider)
                            .value
                            ?.homeStoreLocation;
                        if (store == null) return null;
                        return RiderMapSpec(
                          pins: [MapPin(MapPinKind.store, store)],
                          lineFromRider: true,
                          followKey: offer.id,
                        );
                      },
                    ),
                  ],
                ),
              ),
            ],
          ),
          bottomNavigationBar: TaskActionSheet(
            child: PrimaryActionBar(
              buttonKey: const Key('offer-accept'),
              label: l10n.offerAccept,
              // Accept is the bottom-most, 64 dp target; Reject sits above
              // it with 16 dp between (RD-04).
              secondaryAbove: true,
              primaryHeight: kRiderAcceptHeight,
              busy: accepting,
              onPressed: rejecting ? null : controller.accept,
              errorKey: const Key('offer-error'),
              error: state.error == null
                  ? null
                  : taskErrorText(context, state.error!),
              secondary: [
                OutlinedButton(
                  key: const Key('offer-reject'),
                  onPressed: accepting || rejecting ? null : _reject,
                  child: Text(l10n.offerReject),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// The countdown ring (RD-04): green until the last 10 s, then the danger
/// colour with the "s" unit, plus "Expiring" in the last 5 s. TalkBack
/// reads "Time left to accept: N seconds"; "Expiring" is a live region, so
/// it is announced when it appears.
class _Countdown extends StatelessWidget {
  const _Countdown({required this.seconds, required this.fraction});

  final int seconds;
  final double fraction;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final urgent = seconds <= _OfferScreenState.urgentSeconds;
    final expiring = seconds <= _OfferScreenState.expiringSeconds;
    final color = urgent ? RiderColors.of(context).danger : TaskPalette.brand;
    // The number must fit at large text sizes (RD-12).
    final scaled = 72 * MediaQuery.textScalerOf(context).scale(1);
    final dimension = scaled > 120 ? scaled : 120.0;
    return Column(
      children: [
        Semantics(
          label: l10n.offerTimeLeft(seconds),
          container: true,
          excludeSemantics: true,
          child: Container(
            padding: const EdgeInsets.all(10),
            decoration: const BoxDecoration(
              color: TaskPalette.card,
              shape: BoxShape.circle,
            ),
            child: SizedBox.square(
              dimension: dimension,
              child: Stack(
                fit: StackFit.expand,
                children: [
                  CircularProgressIndicator(
                    value: fraction.clamp(0, 1),
                    strokeWidth: 12,
                    strokeCap: StrokeCap.round,
                    color: color,
                    backgroundColor: TaskPalette.mint,
                  ),
                  Center(
                    child: Text(
                      urgent ? l10n.offerSecondsShort(seconds) : '$seconds',
                      key: const Key('offer-countdown'),
                      style: theme.textTheme.displaySmall?.copyWith(
                        color: color,
                        fontWeight: FontWeight.w900,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        if (expiring)
          Semantics(
            liveRegion: true,
            child: Padding(
              padding: const EdgeInsets.only(top: 12),
              child: TaskPill(
                background: TaskPalette.peach,
                foreground: TaskPalette.dangerText,
                child: Text(
                  l10n.offerExpiring,
                  key: const Key('offer-expiring'),
                  style: theme.textTheme.titleLarge?.copyWith(
                    color: TaskPalette.dangerText,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}

class _RejectChoice {
  const _RejectChoice(this.reason);

  final OfferRejectReason? reason;
}

String _rejectReasonText(AppLocalizations l10n, OfferRejectReason reason) =>
    switch (reason) {
      OfferRejectReason.tooFar => l10n.offerRejectTooFar,
      OfferRejectReason.vehicleIssue => l10n.offerRejectVehicle,
      OfferRejectReason.onBreak => l10n.offerRejectBreak,
      OfferRejectReason.other => l10n.offerRejectOther,
    };

/// One offer fact: an icon in a tinted badge (dark icon, for sun
/// legibility) and 18 sp text, at least 56 dp high (offer.md §1).
class _OfferRow extends StatelessWidget {
  const _OfferRow({
    required this.icon,
    required this.text,
    this.badge = TaskPalette.mint,
    this.badgeForeground = TaskPalette.deep,
    this.bold = false,
    super.key,
  });

  final IconData icon;
  final String text;
  final Color badge;
  final Color badgeForeground;
  final bool bold;

  @override
  Widget build(BuildContext context) => ConstrainedBox(
    constraints: const BoxConstraints(minHeight: 56),
    child: Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        children: [
          TaskIconBadge(
            icon: icon,
            size: 44,
            background: badge,
            foreground: badgeForeground,
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Text(
              text,
              style: TextStyle(
                fontSize: bold ? 20 : 18,
                fontWeight: bold ? FontWeight.w800 : FontWeight.w600,
                color: TaskPalette.text,
              ),
            ),
          ),
        ],
      ),
    ),
  );
}
