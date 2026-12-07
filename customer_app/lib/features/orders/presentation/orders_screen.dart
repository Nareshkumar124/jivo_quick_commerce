import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/formatting/eta_format.dart';
import '../../../shared/formatting/formatters.dart';
import '../../../shared/widgets/product_image.dart';
import '../../../shared/widgets/state_views.dart';
import '../domain/order_history.dart';
import '../../tracking/presentation/order_live.dart';
import 'order_history_controllers.dart';
import 'order_look.dart';
import 'order_texts.dart';

/// "My orders" (`03 §2.10`, screen #25): active orders on top, then past
/// orders, with infinite scroll and pull to refresh.
class OrdersScreen extends ConsumerWidget {
  const OrdersScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    return OrderPageTheme(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.myOrders)),
        body: switch (ref.watch(orderListProvider)) {
          AsyncData(:final value) when value.items.isEmpty => EmptyView(
            key: const Key('orders-empty'),
            message: l10n.ordersEmpty,
            icon: Icons.receipt_long_outlined,
            action: FilledButton(
              onPressed: () => context.go(Routes.home),
              child: Text(l10n.startShopping),
            ),
          ),
          AsyncData(:final value) => _OrderList(state: value),
          AsyncError(:final error) => ErrorRetryView(
            error: error,
            onRetry: () => ref.invalidate(orderListProvider),
          ),
          _ => const SkeletonList(rows: 5),
        },
      ),
    );
  }
}

class _OrderList extends ConsumerWidget {
  const _OrderList({required this.state});

  final OrderListState state;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final controller = ref.read(orderListProvider.notifier);
    final active = state.active;
    final past = state.past;
    // Live status for the first few active orders (`06 §4`): a change
    // re-reads page 1 quietly.
    for (final order in active.take(maxLiveOrdersInList)) {
      ref.listen(orderStatusEventsProvider(order.id), (_, next) {
        final status = next.value?.status;
        if (status != null && status != order.status) {
          controller.refreshQuietly();
        }
      });
    }
    final rows = <Widget>[
      if (active.isNotEmpty) ...[
        _SectionTitle(l10n.ordersActive),
        for (final order in active) OrderListTile(order: order),
      ],
      if (past.isNotEmpty) ...[
        _SectionTitle(l10n.ordersPast),
        for (final order in past) OrderListTile(order: order),
      ],
      if (state.loadingMore)
        const Padding(
          padding: EdgeInsets.all(JivoSpacing.lg),
          child: Center(child: CircularProgressIndicator()),
        )
      else if (state.loadMoreError != null)
        Padding(
          padding: const EdgeInsets.all(JivoSpacing.lg),
          child: Column(
            children: [
              Text(l10n.ordersLoadMoreFailed),
              TextButton(
                onPressed: controller.loadMore,
                child: Text(l10n.retry),
              ),
            ],
          ),
        ),
    ];
    bool nearEnd(ScrollMetrics metrics) {
      if (metrics.extentAfter < 400 &&
          state.hasMore &&
          state.loadMoreError == null) {
        controller.loadMore();
      }
      return false;
    }

    return RefreshIndicator(
      onRefresh: controller.refresh,
      // Metrics too: a first page shorter than the screen never scrolls,
      // so it loads the next page after layout (CA-29).
      child: NotificationListener<ScrollMetricsNotification>(
        onNotification: (notification) => nearEnd(notification.metrics),
        child: NotificationListener<ScrollNotification>(
          onNotification: (notification) => nearEnd(notification.metrics),
          child: ListView(
            key: const Key('orders-list'),
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.only(bottom: CustomerShape.sectionGap),
            children: rows,
          ),
        ),
      ),
    );
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle(this.text);

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(
      CustomerShape.screenPadding,
      CustomerShape.sectionGap,
      CustomerShape.screenPadding,
      JivoSpacing.md,
    ),
    child: OrderSectionTitle(text),
  );
}

/// One order in the list: thumbnails, status chip, number, date, units and
/// the server's total. Opens the order detail.
class OrderListTile extends StatelessWidget {
  const OrderListTile({required this.order, super.key});

  final OrderListItem order;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final muted = theme.textTheme.bodySmall?.copyWith(color: cc.inkSecondary);
    final radius = BorderRadius.circular(CustomerShape.cardRadius);
    return Padding(
      key: Key('order-${order.id}'),
      padding: const EdgeInsets.symmetric(
        horizontal: CustomerShape.screenPadding,
        vertical: JivoSpacing.sm - 2,
      ),
      child: Material(
        color: cc.cardSurface,
        elevation: 4,
        shadowColor: cc.greenShadow,
        shape: RoundedRectangleBorder(borderRadius: radius),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () => context.push(Routes.order(order.id)),
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: CustomerShape.minTap),
            child: Padding(
              padding: const EdgeInsets.all(JivoSpacing.lg),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Align(
                          alignment: Alignment.centerLeft,
                          child: OrderStatusChip(status: order.status),
                        ),
                      ),
                      const SizedBox(width: JivoSpacing.sm),
                      Text(
                        displayRupees(order.grandTotal),
                        style: theme.textTheme.titleMedium?.copyWith(
                          color: cc.ink,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      Icon(Icons.chevron_right, color: cc.inkMuted),
                    ],
                  ),
                  const SizedBox(height: JivoSpacing.md),
                  if (order.imageUrls.isNotEmpty) ...[
                    Row(
                      children: [
                        for (final url in order.imageUrls.take(
                          OrderListItem.maxThumbnails,
                        ))
                          Padding(
                            padding: const EdgeInsets.only(
                              right: JivoSpacing.sm,
                            ),
                            child: ExcludeSemantics(
                              child: Container(
                                width: 40,
                                height: 40,
                                padding: const EdgeInsets.all(3),
                                decoration: BoxDecoration(
                                  color: cc.pageBackground,
                                  borderRadius: BorderRadius.circular(
                                    JivoRadii.md,
                                  ),
                                ),
                                child: ProductImage(url: url),
                              ),
                            ),
                          ),
                        if (order.moreLines > 0)
                          MoreLinesTile(count: order.moreLines),
                      ],
                    ),
                    const SizedBox(height: JivoSpacing.md),
                  ],
                  Text(
                    l10n.orderNumber(order.number),
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: cc.ink,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    [
                      l10n.orderPlacedOn(
                        formatDateTime(order.placedAt ?? order.createdAt),
                      ),
                      l10n.orderItemCount(order.itemCount),
                    ].join(' · '),
                    style: muted,
                  ),
                  if (order.isActive && order.etaAt != null)
                    Padding(
                      padding: const EdgeInsets.only(top: 2),
                      child: Text(
                        l10n.orderArrivingBy(formatArrival(l10n, order.etaAt!)),
                        style: muted?.copyWith(
                          color: cc.brandGreen,
                          fontWeight: FontWeight.w700,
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

/// "+3" after an order row's thumbnails (CA-29): 40 dp, `surface.highest`,
/// `labelLarge`; read as "and 3 more products". The text scales down to
/// fit the tile at large text sizes.
class MoreLinesTile extends StatelessWidget {
  const MoreLinesTile({required this.count, super.key});

  final int count;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return Semantics(
      label: l10n.orderMoreProductsSemantics(count),
      excludeSemantics: true,
      child: Container(
        key: const Key('order-more-lines'),
        width: 40,
        height: 40,
        alignment: Alignment.center,
        padding: const EdgeInsets.all(2),
        decoration: BoxDecoration(
          color: context.customerColors.mintTint,
          borderRadius: BorderRadius.circular(JivoRadii.md),
        ),
        child: FittedBox(
          fit: BoxFit.scaleDown,
          child: Text(
            l10n.orderMoreProductsTile(count),
            style: theme.textTheme.labelLarge?.copyWith(
              color: context.customerColors.brandGreen,
              fontWeight: FontWeight.w800,
            ),
          ),
        ),
      ),
    );
  }
}
