import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/formatting/formatters.dart';
import '../../../shared/widgets/state_views.dart';
import '../../cart/presentation/cart_flow_theme.dart';
import '../../orders/domain/order.dart';
import '../../orders/presentation/pending_payment.dart';
import '../data/payment_launcher.dart';
import 'payment_retry_controller.dart';

/// What checkout knew when the payment didn't complete.
class PaymentFailedArgs {
  const PaymentFailedArgs({required this.order, this.reason, this.error});

  final PlacedOrder order;
  final PaymentFailureReason? reason;
  final Object? error;
}

/// Payment failed / retry (`03 §2.9`, screen #23).
///
/// It shows the server's status first: if the webhook confirmed the payment
/// meanwhile, it moves on to the success screen. A `PAYMENT_PENDING` order
/// offers Retry (until the payment window ends), Change payment method and
/// Cancel order (T5). Back goes Home; the unpaid order stays until it
/// expires.
class PaymentFailedScreen extends ConsumerStatefulWidget {
  const PaymentFailedScreen({required this.orderId, this.args, super.key});

  final int orderId;
  final PaymentFailedArgs? args;

  @override
  ConsumerState<PaymentFailedScreen> createState() =>
      _PaymentFailedScreenState();
}

class _PaymentFailedScreenState extends ConsumerState<PaymentFailedScreen> {
  @override
  void initState() {
    super.initState();
    // Seen now: Home won't open it again by itself this session.
    ref.read(pendingPaymentProvider.notifier).takeAutoOpen(widget.orderId);
  }

  Future<void> _confirmCancel() async {
    final l10n = AppLocalizations.of(context);
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(l10n.cancelOrderConfirm),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(l10n.keepOrder),
          ),
          TextButton(
            key: const Key('confirm-cancel-order'),
            onPressed: () => Navigator.pop(context, true),
            child: Text(l10n.cancelOrder),
          ),
        ],
      ),
    );
    if (confirmed ?? false) {
      await ref.read(paymentRetryProvider(widget.orderId).notifier).cancel();
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final provider = paymentRetryProvider(widget.orderId);
    final state = ref.watch(provider);
    final controller = ref.read(provider.notifier);

    ref.listen(provider, (previous, next) {
      final confirmed = next.confirmed;
      if (confirmed != null && previous?.confirmed == null) {
        context.go(Routes.orderSuccess(confirmed.id), extra: confirmed);
        return;
      }
      final after = next.afterCancel;
      if (after != null && previous?.afterCancel == null) {
        showMessage(context, l10n.orderCancelled);
        context.go(switch (after) {
          AfterCancel.cart => Routes.cart,
          AfterCancel.checkout => Routes.checkout,
        });
      }
    });

    // Until the server answers, show what checkout knew; until a retry,
    // show why checkout's attempt failed.
    final args = widget.args;
    final order = state.order ?? args?.order;
    final reason = state.retried ? state.reason : args?.reason;
    final error = state.error ?? (state.retried ? null : args?.error);
    final Widget body;
    if (order == null) {
      final loadError = state.loadError;
      body = loadError != null && !state.loading
          ? ErrorRetryView(error: loadError, onRetry: controller.reload)
          : const Center(child: CircularProgressIndicator());
    } else {
      body = _Body(
        order: order,
        state: state,
        reason: reason,
        error: error,
        onRetry: controller.retry,
        onChangeMethod: () => controller.cancel(changeMethod: true),
        onCancel: _confirmCancel,
        onCheckAgain: controller.reload,
      );
    }

    return Theme(
      data: cartFlowTheme(Theme.of(context)),
      child: PopScope(
        canPop: false,
        onPopInvokedWithResult: (didPop, _) {
          if (!didPop && !state.busy) context.go(Routes.home);
        },
        child: Scaffold(
          appBar: AppBar(
            automaticallyImplyLeading: false,
            title: Text(l10n.paymentFailedTitle),
            actions: [
              IconButton(
                tooltip: l10n.close,
                onPressed: state.busy ? null : () => context.go(Routes.home),
                icon: const Icon(Icons.close),
              ),
            ],
          ),
          body: body,
        ),
      ),
    );
  }
}

class _Body extends StatelessWidget {
  const _Body({
    required this.order,
    required this.state,
    required this.reason,
    required this.error,
    required this.onRetry,
    required this.onChangeMethod,
    required this.onCancel,
    required this.onCheckAgain,
  });

  final PlacedOrder order;
  final PaymentRetryState state;
  final PaymentFailureReason? reason;
  final Object? error;
  final VoidCallback onRetry;
  final VoidCallback onChangeMethod;
  final VoidCallback onCancel;
  final VoidCallback onCheckAgain;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final expiresAt = order.paymentExpiresAt;
    // The device clock only hides the "Pay by" hint after the window;
    // whether Retry is allowed is the server's `can_retry_payment`.
    final hintOpen =
        expiresAt != null && DateTime.now().toUtc().isBefore(expiresAt);
    final pending = order.status == OrderStatus.paymentPending;
    final error = this.error;
    final unchecked = !state.serverChecked && !state.loading;

    final String headline;
    final List<String> details;
    switch (order.status) {
      case OrderStatus.paymentFailed:
        headline = l10n.paymentFailedTitle;
        details = [l10n.paymentWindowOver(order.number)];
      case OrderStatus.cancelled:
        headline = l10n.orderCancelled;
        details = [l10n.paymentOrderCancelled(order.number)];
      default:
        headline = l10n.paymentFailedTitle;
        details = [
          l10n.paymentNotCompleted(order.number),
          if (error != null)
            describeErrorWithDetails(context, error)
          else if (reason == PaymentFailureReason.cancelled)
            l10n.paymentCancelled,
          if (pending && hintOpen && order.canRetryPayment)
            l10n.paymentPayBy(formatTime(expiresAt)),
          if (state.loading) l10n.checkingPayment,
          if (unchecked) l10n.paymentStatusUnchecked,
        ];
    }

    final cc = context.customerColors;
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(CustomerShape.screenPadding),
        child: Column(
          key: const Key('payment-failed'),
          mainAxisSize: MainAxisSize.min,
          children: [
            Card(
              margin: EdgeInsets.zero,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(
                  CustomerShape.screenPadding,
                  JivoSpacing.xl,
                  CustomerShape.screenPadding,
                  JivoSpacing.lg,
                ),
                child: Column(
                  children: [
                    // A peach well behind the icon, like Home's icon wells.
                    ExcludeSemantics(
                      child: Container(
                        width: 104,
                        height: 104,
                        decoration: BoxDecoration(
                          color: cc.peachTint,
                          shape: BoxShape.circle,
                        ),
                        alignment: Alignment.center,
                        child: Icon(
                          Icons.error_outline,
                          size: 60,
                          color: theme.colorScheme.error,
                        ),
                      ),
                    ),
                    const SizedBox(height: JivoSpacing.lg),
                    Semantics(
                      header: true,
                      child: Text(
                        headline,
                        textAlign: TextAlign.center,
                        style: theme.textTheme.headlineSmall?.copyWith(
                          color: cc.ink,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    ),
                    const SizedBox(height: JivoSpacing.sm),
                    for (final text in details)
                      Padding(
                        padding: const EdgeInsets.only(bottom: JivoSpacing.xs),
                        child: Text(
                          text,
                          textAlign: TextAlign.center,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: cc.inkSecondary,
                          ),
                        ),
                      ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: CustomerShape.sectionGap),
            if (unchecked && pending) ...[
              SizedBox(
                width: double.infinity,
                child: OutlinedButton(
                  key: const Key('check-again'),
                  onPressed: onCheckAgain,
                  child: Text(l10n.checkAgain),
                ),
              ),
              const SizedBox(height: JivoSpacing.sm),
            ],
            if (pending) ...[
              // The main pay action in Home's yellow.
              Theme(
                data: cartYellowActionTheme(Theme.of(context), onDark: false),
                child: BusyButton(
                  key: const Key('retry-payment'),
                  label: l10n.retryPayment,
                  busy: state.action == RetryAction.retrying,
                  onPressed: state.canRetry ? onRetry : null,
                ),
              ),

              const SizedBox(height: JivoSpacing.sm),
              SizedBox(
                width: double.infinity,
                child: OutlinedButton(
                  key: const Key('change-payment-method'),
                  onPressed: state.canCancel ? onChangeMethod : null,
                  child: Text(l10n.changePaymentMethod),
                ),
              ),
              const SizedBox(height: JivoSpacing.sm),
              TextButton(
                key: const Key('cancel-order'),
                onPressed: state.canCancel ? onCancel : null,
                child: Text(l10n.cancelOrder),
              ),
            ] else
              SizedBox(
                width: double.infinity,
                child: FilledButton(
                  key: const Key('back-to-cart'),
                  onPressed: () => context.go(Routes.cart),
                  child: Text(l10n.backToCart),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
