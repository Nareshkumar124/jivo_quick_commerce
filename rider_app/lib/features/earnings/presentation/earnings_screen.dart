import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../shared/widgets/label_value_row.dart';
import '../../../app/providers.dart';
import '../../../app/routes.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/format/ist_format.dart';
import '../../onboarding/domain/validators.dart';
import '../../task/domain/task_rules.dart';
import '../domain/earnings.dart';
import 'earnings_providers.dart';
import 'money_style.dart';
import '../../../shared/errors/rider_error_text.dart';

/// Earnings (04 §2.8, screen 15): today, this week or chosen dates. Every
/// amount, including all totals, is shown exactly as the server sends it.
class EarningsScreen extends ConsumerWidget {
  const EarningsScreen({super.key});

  Future<void> _chooseDates(BuildContext context, WidgetRef ref) async {
    final today = istToday(ref.read(clockProvider)());
    final current = ref.read(earningsSelectionProvider).range;
    final picked = await showDateRangePicker(
      context: context,
      // Up to a year back (the API's limit is an open question).
      firstDate: DateTime(today.year - 1, today.month, today.day),
      lastDate: DateTime(today.year, today.month, today.day),
      initialDateRange: DateTimeRange(
        start: DateTime(
          current.from.year,
          current.from.month,
          current.from.day,
        ),
        end: DateTime(current.to.year, current.to.month, current.to.day),
      ),
    );
    if (picked == null) return;
    ref
        .read(earningsSelectionProvider.notifier)
        .custom(DateRange(dateOnly(picked.start), dateOnly(picked.end)));
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final selection = ref.watch(earningsSelectionProvider);
    final earnings = ref.watch(earningsProvider);
    final notifier = ref.read(earningsSelectionProvider.notifier);

    // Only the selected dates' money is ever shown: while another period
    // loads (or after it failed) the previous period's figures are not.
    final value = earnings.value;
    final current =
        value != null &&
        value.from == selection.range.from &&
        value.to == selection.range.to;
    final Widget body;
    if (current && !earnings.hasError) {
      body = _Summary(summary: value);
    } else if (earnings.hasError && !earnings.isLoading) {
      body = _Error(
        error: ApiError.from(earnings.error!),
        onRetry: () => ref.invalidate(earningsProvider),
      );
    } else if (current) {
      // Pull-to-refresh of the same dates: keep them while reloading.
      body = _Summary(summary: value);
    } else {
      body = const Center(
        child: CircularProgressIndicator(color: MoneyStyle.brandGreen),
      );
    }

    Widget periodPill(
      String key,
      String label,
      EarningsPeriod period,
      ValueChanged<bool> onSelected,
    ) {
      final selected = selection.period == period;
      return ChoiceChip(
        key: Key(key),
        label: Text(label),
        selected: selected,
        onSelected: onSelected,
        showCheckmark: false,
        shape: const StadiumBorder(),
        side: BorderSide(
          color: selected ? MoneyStyle.brandGreen : MoneyStyle.hairline,
        ),
        backgroundColor: MoneyStyle.card,
        selectedColor: MoneyStyle.brandGreen,
        labelStyle: TextStyle(
          color: selected ? MoneyStyle.onDeep : MoneyStyle.ink,
          fontWeight: FontWeight.w700,
        ),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      );
    }

    return Scaffold(
      backgroundColor: MoneyStyle.page,
      appBar: MoneyStyle.appBar(
        title: Text(l10n.earningsTitle),
        actions: [
          TextButton(
            key: const Key('earnings-payouts'),
            style: MoneyStyle.textButton.copyWith(
              foregroundColor: const WidgetStatePropertyAll(MoneyStyle.yellow),
            ),
            onPressed: () => context.push(Routes.payouts),
            child: Text(l10n.payoutsTitle),
          ),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(
              MoneyStyle.pad,
              16,
              MoneyStyle.pad,
              4,
            ),
            child: Align(
              alignment: AlignmentDirectional.centerStart,
              child: Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  periodPill(
                    'period-today',
                    l10n.earningsToday,
                    EarningsPeriod.today,
                    (_) => notifier.select(EarningsPeriod.today),
                  ),
                  periodPill(
                    'period-week',
                    l10n.earningsThisWeek,
                    EarningsPeriod.thisWeek,
                    (_) => notifier.select(EarningsPeriod.thisWeek),
                  ),
                  periodPill(
                    'period-custom',
                    l10n.earningsChooseDates,
                    EarningsPeriod.custom,
                    (_) => _chooseDates(context, ref),
                  ),
                ],
              ),
            ),
          ),
          Expanded(child: body),
        ],
      ),
    );
  }
}

class _Summary extends ConsumerWidget {
  const _Summary({required this.summary});

  final EarningsSummary summary;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final range = summary.from == summary.to
        ? istDate(context, summary.from)
        : l10n.dateRange(
            istDate(context, summary.from),
            istDate(context, summary.to),
          );
    final byType = [
      for (final type in EarningType.values)
        if (summary.totalsByType[type] case final amount?)
          _AmountRow(
            key: Key('earnings-type-${type.wireValue}'),
            label: earningTypeText(l10n, type),
            amount: amount,
          ),
    ];
    return RefreshIndicator(
      color: MoneyStyle.brandGreen,
      onRefresh: () async {
        try {
          ref.invalidate(earningsProvider);
          await ref.read(earningsProvider.future);
        } on Object {
          // Shown by the screen (error with Retry).
        }
      },
      child: ListView(
        key: const Key('earnings-list'),
        padding: const EdgeInsets.fromLTRB(
          MoneyStyle.pad,
          12,
          MoneyStyle.pad,
          MoneyStyle.sectionGap,
        ),
        children: [
          // Hero: the dates and their total, the key amount in yellow.
          MoneyCard(
            color: MoneyStyle.deepGreen,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  range,
                  key: const Key('earnings-range'),
                  style: theme.textTheme.bodyLarge?.copyWith(
                    color: MoneyStyle.onDeepSecondary,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  formatRupees(summary.total),
                  key: const Key('earnings-total'),
                  style: theme.textTheme.displaySmall?.copyWith(
                    color: MoneyStyle.yellow,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 10),
                MoneyPill(
                  color: MoneyStyle.yellow,
                  child: Text(
                    l10n.earningsOrders(summary.ordersCount),
                    style: theme.textTheme.labelLarge?.copyWith(
                      color: MoneyStyle.onYellow,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                ),
              ],
            ),
          ),
          if (byType.isNotEmpty)
            MoneyCard(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Column(children: byType),
            ),
          if (summary.orders.isNotEmpty) ...[
            MoneySectionTitle(l10n.earningsPerOrder),
            for (final order in summary.orders)
              MoneyCard(
                key: Key('earnings-order-${order.orderNumber}'),
                padding: const EdgeInsets.symmetric(vertical: 8),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    _AmountRow(
                      label: l10n.taskOrderNumber(order.orderNumber),
                      sublabel: istDateTime(context, order.completedAt),
                      amount: order.total,
                      bold: true,
                    ),
                    if (order.lines.isNotEmpty)
                      const Divider(
                        height: 8,
                        indent: MoneyStyle.pad,
                        endIndent: MoneyStyle.pad,
                        color: MoneyStyle.hairline,
                      ),
                    for (final line in order.lines)
                      _AmountRow(
                        label: earningTypeText(l10n, line.type),
                        amount: line.amount,
                        dense: true,
                      ),
                  ],
                ),
              ),
            if (summary.ordersTruncated)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
                child: Text(
                  l10n.earningsOrdersTruncated,
                  key: const Key('earnings-orders-truncated'),
                  style: theme.textTheme.bodyMedium?.copyWith(
                    color: MoneyStyle.inkSecondary,
                  ),
                ),
              ),
          ],
          if (summary.adjustments.isNotEmpty) ...[
            MoneySectionTitle(l10n.earningsAdjustments),
            MoneyCard(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Column(
                children: [
                  for (final adjustment in summary.adjustments)
                    _AmountRow(
                      label: earningTypeText(l10n, adjustment.line.type),
                      sublabel: [
                        if (adjustment.line.note != null) adjustment.line.note!,
                        istDateTime(context, adjustment.recordedAt),
                      ].join(' · '),
                      amount: adjustment.line.amount,
                    ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}

String earningTypeText(AppLocalizations l10n, EarningType type) =>
    switch (type) {
      EarningType.base => l10n.earningBase,
      EarningType.distance => l10n.earningDistance,
      EarningType.tip => l10n.earningTip,
      EarningType.incentive => l10n.earningIncentive,
      EarningType.penalty => l10n.earningPenalty,
    };

/// A label and an amount exactly as sent (negative amounts in red).
class _AmountRow extends StatelessWidget {
  const _AmountRow({
    required this.label,
    required this.amount,
    this.sublabel,
    this.bold = false,
    this.dense = false,
    super.key,
  });

  final String label;
  final String? sublabel;
  final String amount;
  final bool bold;
  final bool dense;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final negative = amount.trim().startsWith('-');
    final style =
        (dense ? theme.textTheme.bodyMedium : theme.textTheme.titleMedium)
            ?.copyWith(
              fontWeight: bold ? FontWeight.w800 : FontWeight.w700,
              color: negative ? MoneyStyle.danger : MoneyStyle.ink,
            );
    final labelStyle =
        (dense ? theme.textTheme.bodyMedium : theme.textTheme.bodyLarge)
            ?.copyWith(
              color: dense ? MoneyStyle.inkSecondary : MoneyStyle.ink,
              fontWeight: bold ? FontWeight.w800 : FontWeight.w600,
            );
    return Padding(
      padding: EdgeInsets.symmetric(
        horizontal: MoneyStyle.pad,
        vertical: dense ? 3 : 10,
      ),
      child: LabelValueRow(
        label: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(label, style: labelStyle),
            if (sublabel != null)
              Text(
                sublabel!,
                style: theme.textTheme.bodySmall?.copyWith(
                  color: MoneyStyle.inkMuted,
                ),
              ),
          ],
        ),
        value: Text(
          formatRupees(amount),
          style: style,
          textAlign: TextAlign.end,
        ),
      ),
    );
  }
}

class _Error extends StatelessWidget {
  const _Error({required this.error, required this.onRetry});

  final ApiError error;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => Center(
    child: Padding(
      padding: const EdgeInsets.all(MoneyStyle.sectionGap),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const MoneyIconWell(
            icon: Icons.cloud_off,
            background: MoneyStyle.peach,
            foreground: MoneyStyle.danger,
          ),
          const SizedBox(height: 16),
          Text(
            riderApiErrorMessage(context, error),
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.bodyLarge
                ?.copyWith(color: MoneyStyle.ink),
          ),
          const SizedBox(height: 16),
          FilledButton(
            key: const Key('earnings-retry'),
            style: MoneyStyle.primaryButton,
            onPressed: onRetry,
            child: Text(AppLocalizations.of(context).retry),
          ),
        ],
      ),
    ),
  );
}
