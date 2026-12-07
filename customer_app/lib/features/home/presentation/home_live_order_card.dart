import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/repositories.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/formatting/eta_format.dart';
import '../../orders/domain/order.dart';
import '../../orders/presentation/active_order_card.dart'
    show activeOrdersProvider;
import '../../orders/presentation/order_texts.dart';
import '../../orders/presentation/pending_payment.dart';
import '../../tracking/presentation/order_live.dart';

/// Which of the four home progress steps (Placed, Packed, On the way,
/// Delivered) [status] has reached: 0 to 3, or null off the happy path.
int? homeOrderStep(OrderStatus status) => switch (status) {
  OrderStatus.placed || OrderStatus.accepted || OrderStatus.packing => 0,
  OrderStatus.packed => 1,
  OrderStatus.outForDelivery => 2,
  OrderStatus.delivered => 3,
  _ => null,
};

/// Home v3: the newest order in progress as a white card that overlaps the
/// header ("ORDER PLACED · Arriving by 6:51 pm · Track", a four-step bar,
/// "+1 more order in progress · See all"). Same data and rules as the
/// CA-10 card: [activeOrdersProvider] (filled with the pending-payment
/// check), a status message on the shown order's socket re-reads the list,
/// a failed delivery opens the order detail, and the delivery OTP itself is
/// never shown. Nothing when there is no order in progress.
class HomeLiveOrderCard extends ConsumerWidget {
  const HomeLiveOrderCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final orders = ref.watch(activeOrdersProvider);
    if (orders.isEmpty) return const SizedBox.shrink();
    final order = orders.first;
    // The socket shared with My orders, the detail and tracking.
    ref.listen(orderStatusEventsProvider(order.id), (_, next) {
      if (next.hasValue) ref.read(pendingPaymentProvider.notifier).check();
    });
    final cc = context.customerColors;
    final more = orders.length - 1;
    return Material(
      key: const Key('home-live-order'),
      color: cc.cardSurface,
      elevation: 6,
      shadowColor: cc.greenShadow,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
      ),
      clipBehavior: Clip.antiAlias,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _Main(order: order),
          if (more > 0) ...[
            Divider(
              height: 1,
              indent: JivoSpacing.lg,
              endIndent: JivoSpacing.lg,
              color: cc.mintTint,
            ),
            _MoreOrders(count: more),
          ],
        ],
      ),
    );
  }
}

class _Main extends ConsumerWidget {
  const _Main({required this.order});

  final PlacedOrder order;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final cc = context.customerColors;
    final status = order.status;
    final failed = status == OrderStatus.deliveryFailed;
    final known = status != OrderStatus.unknown;
    final tracks = !failed && known && ref.watch(trackingAvailableProvider);
    final title = known
        ? orderStatusLabel(l10n, status)
        : l10n.orderStatusUnknown;
    final eta = order.etaAt;
    final showEta = !failed && known && eta != null;
    final detail = failed
        ? l10n.activeOrderDeliveryFailedBody
        : showEta
        ? l10n.orderArrivingBy(formatArrival(l10n, eta))
        : l10n.orderNumber(order.number);
    final otpReady = status == OrderStatus.outForDelivery;
    final step = failed ? null : homeOrderStep(status);
    final accent = failed ? scheme.error : cc.brandGreen;
    final large = MediaQuery.textScalerOf(context).scale(14) / 14 >= 1.5;

    void open() => context.push(
      tracks ? Routes.orderTracking(order.id) : Routes.order(order.id),
    );

    final statusRow = Row(
      children: [
        Container(
          width: 8,
          height: 8,
          decoration: BoxDecoration(color: accent, shape: BoxShape.circle),
        ),
        const SizedBox(width: JivoSpacing.sm),
        Flexible(
          child: Text(
            title.toUpperCase(),
            maxLines: 2,
            overflow: TextOverflow.ellipsis,
            style: theme.textTheme.labelLarge?.copyWith(
              color: accent,
              fontWeight: FontWeight.w800,
              letterSpacing: 0.6,
            ),
          ),
        ),
      ],
    );

    final Widget when = showEta
        ? Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                l10n.homeArrivingByLabel,
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: cc.inkSecondary,
                ),
              ),
              Text(
                formatArrival(l10n, eta),
                style: theme.textTheme.headlineMedium?.copyWith(
                  color: cc.deepGreen,
                  fontWeight: FontWeight.w800,
                  height: 1.1,
                  letterSpacing: -0.5,
                ),
              ),
            ],
          )
        : Text(
            detail,
            style: theme.textTheme.bodyLarge?.copyWith(
              color: failed ? scheme.onSurface : cc.ink,
              fontWeight: FontWeight.w600,
            ),
          );

    final button = DecoratedBox(
      decoration: BoxDecoration(
        color: failed ? scheme.error : cc.brandGreen,
        borderRadius: BorderRadius.circular(JivoRadii.pill),
      ),
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: kJivoMinTouchTarget),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                tracks ? Icons.location_on_outlined : Icons.receipt_long,
                size: 20,
                color: Colors.white,
              ),
              const SizedBox(width: 6),
              Flexible(
                child: Text(
                  tracks ? l10n.activeOrderTrack : l10n.activeOrderDetails,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: theme.textTheme.labelLarge?.copyWith(
                    color: Colors.white,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );

    final summary = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        statusRow,
        const SizedBox(height: JivoSpacing.xs),
        when,
        if (otpReady)
          Padding(
            padding: const EdgeInsets.only(top: JivoSpacing.xs),
            child: Row(
              key: const Key('active-order-otp-ready'),
              children: [
                Icon(Icons.pin_outlined, size: 16, color: cc.brandGreen),
                const SizedBox(width: JivoSpacing.xs),
                Flexible(
                  child: Text(
                    l10n.activeOrderOtpReady,
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: cc.brandGreen,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ],
            ),
          ),
      ],
    );

    return Semantics(
      key: const Key('active-order-card'),
      button: true,
      label: l10n.activeOrderSemantics(
        [title, detail, if (otpReady) l10n.activeOrderOtpReady].join('. '),
        tracks ? l10n.activeOrderOpensTracking : l10n.activeOrderOpensDetails,
      ),
      // The content's own semantics (and the InkWell's) are excluded, so
      // the tap action is declared here.
      onTap: open,
      excludeSemantics: true,
      child: InkWell(
        key: const Key('active-order-track'),
        onTap: open,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(
            JivoSpacing.lg,
            JivoSpacing.lg,
            JivoSpacing.lg,
            JivoSpacing.md,
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (large) ...[
                summary,
                const SizedBox(height: JivoSpacing.md),
                Align(alignment: Alignment.centerLeft, child: button),
              ] else
                Row(
                  crossAxisAlignment: CrossAxisAlignment.center,
                  children: [
                    Expanded(child: summary),
                    const SizedBox(width: JivoSpacing.md),
                    button,
                  ],
                ),
              if (step != null) ...[
                const SizedBox(height: JivoSpacing.lg),
                _Progress(step: step),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

/// Four bars with their labels; the reached steps in brand green.
class _Progress extends StatelessWidget {
  const _Progress({required this.step});

  final int step;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final labels = [
      l10n.orderStagePlaced,
      l10n.homeStepPacked,
      l10n.orderStageOnTheWay,
      l10n.orderStageDelivered,
    ];
    return Row(
      key: const Key('home-order-progress'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (var i = 0; i < labels.length; i++) ...[
          if (i > 0) const SizedBox(width: 6),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  key: ValueKey(
                    'home-order-step-$i-${i <= step ? 'on' : 'off'}',
                  ),
                  height: 6,
                  decoration: BoxDecoration(
                    color: i <= step ? cc.brandGreen : cc.mintTint,
                    borderRadius: BorderRadius.circular(JivoRadii.pill),
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  labels[i],
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: theme.textTheme.labelMedium?.copyWith(
                    color: i == step ? cc.brandGreen : cc.inkMuted,
                    fontWeight: i == step ? FontWeight.w800 : FontWeight.w500,
                  ),
                ),
              ],
            ),
          ),
        ],
      ],
    );
  }
}

/// "+1 more order in progress · See all", one 48 dp button to My orders.
class _MoreOrders extends StatelessWidget {
  const _MoreOrders({required this.count});

  final int count;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    return InkWell(
      key: const Key('active-orders-more'),
      onTap: () => context.go(Routes.orders),
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: kJivoMinTouchTarget),
        child: Padding(
          padding: const EdgeInsets.symmetric(
            horizontal: JivoSpacing.lg,
            vertical: JivoSpacing.sm,
          ),
          child: Row(
            children: [
              Expanded(
                child: Text(
                  l10n.activeOrderMore(count),
                  style: theme.textTheme.bodyMedium?.copyWith(
                    color: cc.inkSecondary,
                  ),
                ),
              ),
              const SizedBox(width: JivoSpacing.sm),
              Text(
                l10n.activeOrderSeeAll,
                style: theme.textTheme.labelLarge?.copyWith(
                  color: cc.brandGreen,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
