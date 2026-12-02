import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/repositories.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../domain/order.dart';
import 'active_order_card.dart';

/// The order still waiting for payment, if any (`03 §2.9` edge case: the app
/// was killed mid-payment). Home asks on start and on refresh
/// (`GET /orders/?status=active`); the payment screen then shows the
/// server's status, webhook-confirmed or not.
class PendingPaymentController extends Notifier<PlacedOrder?> {
  final _autoOpened = <int>{};

  @override
  PlacedOrder? build() => null;

  /// Looks for a `PAYMENT_PENDING` order. A failure keeps the last answer:
  /// this is a convenience, never a gate.
  Future<void> check() async {
    if (!ref.read(cartAvailableProvider)) return;
    try {
      final orders = await ref.read(orderRepositoryProvider).activeOrders();
      if (!ref.mounted) return;
      // The same answer feeds Home's active-order card (CA-10).
      ref.read(activeOrdersProvider.notifier).set(orders);
      state = orders
          .where((order) => order.status == OrderStatus.paymentPending)
          .firstOrNull;
    } catch (_) {
      // Keep the last answer.
    }
  }

  /// True once per order per app session: the payment screen opens by
  /// itself the first time a pending order is found, after that only from
  /// the banner.
  bool takeAutoOpen(int orderId) => _autoOpened.add(orderId);
}

final pendingPaymentProvider =
    NotifierProvider<PendingPaymentController, PlacedOrder?>(
      PendingPaymentController.new,
    );

/// Re-checks after an order changed state (paid, cancelled, left unpaid).
void refreshPendingPayment(Ref ref) =>
    ref.read(pendingPaymentProvider.notifier).check();

/// Home: "Order X is waiting for payment · Pay now". Also opens the
/// payment screen once, the first time a pending order is found.
class PendingPaymentBanner extends ConsumerStatefulWidget {
  const PendingPaymentBanner({super.key});

  @override
  ConsumerState<PendingPaymentBanner> createState() =>
      _PendingPaymentBannerState();
}

class _PendingPaymentBannerState extends ConsumerState<PendingPaymentBanner> {
  @override
  void initState() {
    super.initState();
    Future.microtask(() {
      if (mounted) ref.read(pendingPaymentProvider.notifier).check();
    });
  }

  void _open(PlacedOrder order) => context.push(Routes.paymentFailed(order.id));

  @override
  Widget build(BuildContext context) {
    ref.listen(pendingPaymentProvider, (previous, next) {
      if (next != null &&
          previous?.id != next.id &&
          ref.read(pendingPaymentProvider.notifier).takeAutoOpen(next.id)) {
        _open(next);
      }
    });
    final order = ref.watch(pendingPaymentProvider);
    if (order == null) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final cc = context.customerColors;
    final radius = BorderRadius.circular(CustomerShape.cardRadius);
    return Padding(
      padding: const EdgeInsets.fromLTRB(
        CustomerShape.screenPadding,
        0,
        CustomerShape.screenPadding,
        JivoSpacing.md,
      ),
      child: Material(
        key: const Key('pending-payment-banner'),
        color: scheme.errorContainer,
        borderRadius: radius,
        child: InkWell(
          borderRadius: radius,
          onTap: () => _open(order),
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: kJivoMinTouchTarget),
            child: Padding(
              padding: const EdgeInsets.all(JivoSpacing.md),
              child: Row(
                children: [
                  ExcludeSemantics(
                    child: Container(
                      width: 40,
                      height: 40,
                      alignment: Alignment.center,
                      decoration: BoxDecoration(
                        color: cc.cardSurface,
                        borderRadius: BorderRadius.circular(
                          CustomerShape.buttonRadius,
                        ),
                      ),
                      child: Icon(
                        Icons.payment,
                        size: 22,
                        color: scheme.onErrorContainer,
                      ),
                    ),
                  ),
                  const SizedBox(width: JivoSpacing.md),
                  Expanded(
                    child: Text(
                      l10n.pendingPaymentBanner(order.number),
                      style: theme.textTheme.bodyMedium?.copyWith(
                        color: scheme.onErrorContainer,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  const SizedBox(width: JivoSpacing.sm),
                  DecoratedBox(
                    decoration: BoxDecoration(
                      color: cc.yellow,
                      borderRadius: BorderRadius.circular(JivoRadii.pill),
                    ),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 14,
                        vertical: JivoSpacing.sm,
                      ),
                      child: Text(
                        l10n.pendingPaymentAction,
                        style: theme.textTheme.labelLarge?.copyWith(
                          color: cc.onYellow,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
