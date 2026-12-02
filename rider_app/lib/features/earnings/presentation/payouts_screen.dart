import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../shared/widgets/label_value_row.dart';
import '../../../app/routes.dart';

import '../../../l10n/app_localizations.dart';
import '../../../shared/format/ist_format.dart';
import '../../../shared/widgets/paged_list_view.dart';
import '../../support/domain/support_models.dart';
import '../../task/domain/task_rules.dart';
import '../domain/earnings.dart';
import 'earnings_providers.dart';
import 'money_style.dart';

/// Payout history (04 §2.8): period, amount, status and the bank
/// reference, as Finance recorded them, with "Get help" on each payout (a
/// PAYOUT ticket linked to it).
class PayoutsScreen extends ConsumerWidget {
  const PayoutsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(payoutsProvider);
    final notifier = ref.read(payoutsProvider.notifier);
    return Scaffold(
      backgroundColor: MoneyStyle.page,
      appBar: MoneyStyle.appBar(title: Text(l10n.payoutsTitle)),
      body: PagedListView(
        state: state,
        onRefresh: notifier.refresh,
        onLoadMore: notifier.loadMore,
        emptyText: l10n.payoutsEmpty,
        emptyIcon: Icons.payments_outlined,
        itemBuilder: (context, payout) => _PayoutTile(payout: payout),
      ),
    );
  }
}

class _PayoutTile extends StatelessWidget {
  const _PayoutTile({required this.payout});

  final Payout payout;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final paid = payout.status == PayoutStatus.paid;
    final period = l10n.dateRange(
      istDate(context, payout.periodStart),
      istDate(context, payout.periodEnd),
    );
    final detailStyle = theme.textTheme.bodyMedium?.copyWith(
      color: MoneyStyle.inkSecondary,
    );
    return MoneyCard(
      key: Key('payout-${payout.id}'),
      padding: const EdgeInsets.fromLTRB(
        MoneyStyle.pad,
        MoneyStyle.pad,
        MoneyStyle.pad,
        8,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          LabelValueRow(
            leading: MoneyIconWell(
              icon: paid ? Icons.account_balance : Icons.schedule,
              background: paid ? MoneyStyle.mint : MoneyStyle.cream,
              foreground: paid ? MoneyStyle.brandGreen : MoneyStyle.amberInk,
            ),
            label: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  period,
                  style: theme.textTheme.titleMedium?.copyWith(
                    color: MoneyStyle.ink,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 6),
                MoneyPill(
                  color: paid ? MoneyStyle.mint : MoneyStyle.cream,
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 4,
                  ),
                  child: Text(
                    paid ? l10n.payoutPaid : l10n.payoutPending,
                    key: Key('payout-${payout.id}-status'),
                    style: theme.textTheme.labelLarge?.copyWith(
                      color: paid ? MoneyStyle.brandGreen : MoneyStyle.amberInk,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                ),
              ],
            ),
            value: Text(
              formatRupees(payout.amount),
              textAlign: TextAlign.end,
              style: theme.textTheme.titleLarge?.copyWith(
                color: MoneyStyle.ink,
                fontWeight: FontWeight.w800,
              ),
            ),
          ),
          if (payout.reference != null || payout.paidAt != null) ...[
            const SizedBox(height: 10),
            if (payout.reference case final reference?)
              Text(l10n.payoutReference(reference), style: detailStyle),
            if (payout.paidAt case final paidAt?)
              Text(
                l10n.payoutPaidOn(istDayOf(context, paidAt)),
                style: detailStyle,
              ),
          ],
          Align(
            alignment: Alignment.centerRight,
            child: TextButton.icon(
              key: Key('payout-${payout.id}-help'),
              style: MoneyStyle.textButton,
              onPressed: () => context.push(
                Routes.newTicket(
                  topic: RiderTicketTopic.payout.code,
                  payoutId: payout.id,
                  label: period,
                ),
              ),
              icon: const Icon(Icons.support_agent),
              label: Text(l10n.payoutGetHelp),
            ),
          ),
        ],
      ),
    );
  }
}
