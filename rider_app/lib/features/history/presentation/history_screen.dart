import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../app/routes.dart';
import '../../../app/theme.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/format/ist_format.dart';
import '../../../shared/widgets/paged_list_view.dart';
import '../../earnings/presentation/money_style.dart';
import '../../task/domain/task_rules.dart';
import '../../task/domain/task_status.dart';
import '../../task/presentation/task_text.dart';
import '../domain/task_history.dart';
import 'history_providers.dart';

/// Past tasks (04 §2.8, screen 17): order number, date, store to drop,
/// distance, payout and how it ended.
class HistoryScreen extends ConsumerWidget {
  const HistoryScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(taskHistoryProvider);
    final notifier = ref.read(taskHistoryProvider.notifier);
    return Scaffold(
      backgroundColor: MoneyStyle.page,
      appBar: MoneyStyle.appBar(title: Text(l10n.historyTitle)),
      body: PagedListView(
        state: state,
        onRefresh: notifier.refresh,
        onLoadMore: notifier.loadMore,
        emptyText: l10n.historyEmpty,
        emptyIcon: Icons.history,
        itemBuilder: (context, entry) => _HistoryTile(entry: entry),
      ),
    );
  }
}

String historyStatusText(AppLocalizations l10n, TaskStatus status) =>
    switch (status) {
      TaskStatus.delivered => l10n.historyDelivered,
      TaskStatus.returned => l10n.historyReturned,
      TaskStatus.cancelled => l10n.historyCancelled,
      TaskStatus.failed || TaskStatus.returning => l10n.historyFailed,
      _ => l10n.historyOther,
    };

/// How a past task ended, as an icon and words in calm colours (UX audit
/// RA-19): a cancellation (often the store or the customer, before
/// pickup) is grey, not red like a delivery that did not happen.
class HistoryStatusLabel extends StatelessWidget {
  const HistoryStatusLabel({
    required this.status,
    this.textKey,
    this.style,
    super.key,
  });

  final TaskStatus status;
  final Key? textKey;
  final TextStyle? style;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final colors = RiderColors.of(context);
    final (icon, color) = switch (status) {
      TaskStatus.delivered => (Icons.check_circle, colors.onlineBg),
      TaskStatus.cancelled => (Icons.cancel, colors.textSecondary),
      TaskStatus.failed ||
      TaskStatus.returning ||
      TaskStatus.returned => (Icons.undo, colors.danger),
      _ => (Icons.info_outline, colors.textSecondary),
    };
    final text = historyStatusText(l10n, status);
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        ExcludeSemantics(
          child: Icon(
            icon,
            key: Key('history-status-icon-${status.name}'),
            color: color,
            size: 20,
          ),
        ),
        const SizedBox(width: 4),
        Flexible(
          child: Text(
            text,
            key: textKey,
            style: (style ?? Theme.of(context).textTheme.labelLarge)?.copyWith(
              color: color,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
      ],
    );
  }
}

class _HistoryTile extends StatelessWidget {
  const _HistoryTile({required this.entry});

  final TaskHistoryEntry entry;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final detailStyle = theme.textTheme.bodyMedium?.copyWith(
      color: MoneyStyle.inkSecondary,
    );
    return MoneyCard(
      key: Key('history-${entry.taskId}'),
      onTap: () => context.push(Routes.historyDetail(entry.taskId)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  l10n.taskOrderNumber(entry.orderNumber),
                  style: theme.textTheme.titleMedium?.copyWith(
                    color: MoneyStyle.ink,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
              const SizedBox(width: 8),
              Flexible(
                child: HistoryStatusLabel(
                  status: entry.status,
                  textKey: Key('history-${entry.taskId}-status'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 4),
          Text(istDateTime(context, entry.completedAt), style: detailStyle),
          const SizedBox(height: 4),
          Text(
            l10n.historyRoute(entry.storeName, entry.dropLocality),
            style: theme.textTheme.bodyMedium?.copyWith(
              color: MoneyStyle.ink,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              // Keeps the payout on the right when there is no distance.
              Expanded(
                child: entry.distanceKm == null
                    ? const SizedBox.shrink()
                    : Align(
                        alignment: AlignmentDirectional.centerStart,
                        child: MoneyPill(
                          color: MoneyStyle.aqua,
                          padding: const EdgeInsets.symmetric(
                            horizontal: 10,
                            vertical: 4,
                          ),
                          child: Text(
                            distanceText(l10n, entry.distanceKm),
                            style: theme.textTheme.labelLarge?.copyWith(
                              color: MoneyStyle.teal,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                      ),
              ),
              if (entry.payout case final payout?)
                Flexible(
                  child: MoneyPill(
                    color: MoneyStyle.mint,
                    child: Text(
                      formatRupees(payout),
                      style: theme.textTheme.titleMedium?.copyWith(
                        color: MoneyStyle.deepGreen,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }
}
