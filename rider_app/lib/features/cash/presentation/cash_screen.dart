import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/widgets/label_value_row.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/format/ist_format.dart';
import '../../../shared/paged_list_controller.dart';
import '../../../shared/widgets/paged_list_view.dart';
import '../../earnings/presentation/money_style.dart';
import '../../task/domain/task_rules.dart';
import '../domain/cash_ledger.dart';
import 'cash_providers.dart';
import 'deposit_cash_banner.dart';

/// Cash in hand and the ledger (04 §2.7, screen 16): COD collected per
/// order, deposits recorded by the store manager, adjustments, by date.
/// When the server says `deposit_required` (at the limit, or a COD order
/// was skipped as it would have gone over it; DL-61 b) a "Deposit cash"
/// banner explains that only prepaid orders come until the rider deposits
/// at the home store. Deposits are recorded by the store manager (ops
/// console) and show here as ledger entries.
class CashScreen extends ConsumerWidget {
  const CashScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final state = ref.watch(cashLedgerProvider);
    final notifier = ref.read(cashLedgerProvider.notifier);
    final summary = state.header;

    // Day headers are inserted between entries: grouping is display only,
    // no amounts are added up.
    final rows = <_CashRow>[
      for (final (day, entries) in groupByIstDay(state.items)) ...[
        _DayRow(day),
        for (final entry in entries) _EntryRow(entry),
      ],
    ];
    final display = PagedListState<_CashRow, CashSummary>(
      items: rows,
      header: state.header,
      nextPage: state.nextPage,
      loading: state.loading,
      loaded: state.loaded,
      error: state.error,
    );

    return Scaffold(
      backgroundColor: MoneyStyle.page,
      appBar: MoneyStyle.appBar(title: Text(l10n.cashTitle)),
      body: PagedListView<_CashRow, CashSummary>(
        state: display,
        onRefresh: notifier.refresh,
        onLoadMore: notifier.loadMore,
        emptyText: l10n.cashEmpty,
        emptyIcon: Icons.account_balance_wallet_outlined,
        header: [
          if (summary != null) ...[
            if (summary.depositRequired)
              DepositCashBanner(
                limitReached: summary.limitReached,
                cashLimit: summary.cashLimit,
                showLedgerLink: false,
                margin: const EdgeInsets.only(bottom: MoneyStyle.itemGap),
              ),
            // Hero: cash in hand (the key amount, in yellow) and the limit.
            MoneyCard(
              color: MoneyStyle.deepGreen,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    l10n.cashInHand,
                    style: theme.textTheme.bodyLarge?.copyWith(
                      color: MoneyStyle.onDeepSecondary,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    formatRupees(summary.cashInHand),
                    key: const Key('cash-in-hand'),
                    style: theme.textTheme.displaySmall?.copyWith(
                      color: MoneyStyle.yellow,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                  const SizedBox(height: 10),
                  MoneyPill(
                    color: MoneyStyle.yellow,
                    child: Text(
                      l10n.cashLimit(formatRupees(summary.cashLimit)),
                      style: theme.textTheme.labelLarge?.copyWith(
                        color: MoneyStyle.onYellow,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                  if (summary.homeStoreName case final store?) ...[
                    const SizedBox(height: 12),
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const ExcludeSemantics(
                          child: Icon(
                            Icons.storefront,
                            size: 20,
                            color: MoneyStyle.onDeepSecondary,
                          ),
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            l10n.cashDepositWhere(store),
                            key: const Key('cash-deposit-where'),
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: MoneyStyle.onDeep,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
          ],
        ],
        itemBuilder: (context, row) => switch (row) {
          _DayRow(:final day) => MoneySectionTitle(
            istDate(context, day),
            textKey: Key('cash-day-${day.toIso8601String()}'),
          ),
          _EntryRow(:final entry) => _EntryTile(entry: entry),
        },
      ),
    );
  }
}

/// One line of the ledger list: a day header or an entry.
sealed class _CashRow {
  const _CashRow();
}

class _DayRow extends _CashRow {
  const _DayRow(this.day);

  /// The IST date (UTC-midnight value).
  final DateTime day;
}

class _EntryRow extends _CashRow {
  const _EntryRow(this.entry);

  final CashEntry entry;
}

class _EntryTile extends StatelessWidget {
  const _EntryTile({required this.entry});

  final CashEntry entry;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final (icon, title, tint, ink) = switch (entry.type) {
      CashEntryType.codCollected => (
        Icons.payments,
        switch (entry.orderNumber) {
          final order? => l10n.cashCodCollected(order),
          null => l10n.cashCodCollectedNoOrder,
        },
        MoneyStyle.mint,
        MoneyStyle.brandGreen,
      ),
      CashEntryType.deposit => (
        Icons.account_balance,
        l10n.cashDeposit,
        MoneyStyle.blue,
        MoneyStyle.blueInk,
      ),
      CashEntryType.adjustment => (
        Icons.tune,
        l10n.cashAdjustment,
        MoneyStyle.cream,
        MoneyStyle.amberInk,
      ),
    };
    final negative = entry.amount.trim().startsWith('-');
    final detailStyle = theme.textTheme.bodySmall?.copyWith(
      color: MoneyStyle.inkMuted,
    );
    return MoneyCard(
      key: Key('cash-entry-${entry.id}'),
      padding: const EdgeInsets.all(16),
      child: LabelValueRow(
        leading: MoneyIconWell(icon: icon, background: tint, foreground: ink),
        label: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              title,
              style: theme.textTheme.titleSmall?.copyWith(
                color: MoneyStyle.ink,
                fontWeight: FontWeight.w700,
              ),
            ),
            Text(
              [
                istTime(context, entry.recordedAt),
                if (entry.note != null) entry.note!,
              ].join(' · '),
              style: detailStyle,
            ),
            Text(
              l10n.cashBalanceAfter(formatRupees(entry.balanceAfter)),
              style: detailStyle,
            ),
          ],
        ),
        value: Text(
          formatRupees(entry.amount),
          textAlign: TextAlign.end,
          style: theme.textTheme.titleMedium?.copyWith(
            fontWeight: FontWeight.w800,
            color: negative ? MoneyStyle.danger : MoneyStyle.ink,
          ),
        ),
      ),
    );
  }
}
