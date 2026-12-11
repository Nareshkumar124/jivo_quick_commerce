import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../shared/widgets/label_value_row.dart';
import '../../../app/routes.dart';

import '../../../l10n/app_localizations.dart';
import '../../../shared/errors/rider_error_text.dart';
import '../../../shared/format/ist_format.dart';
import '../../earnings/presentation/earnings_screen.dart';
import '../../earnings/presentation/money_style.dart';
import '../../support/domain/support_models.dart';
import '../../task/domain/rider_task.dart';
import '../../task/domain/task_rules.dart';
import '../../task/presentation/task_text.dart';
import '../domain/task_history.dart';
import 'history_providers.dart';
import 'history_screen.dart';

/// One past task (04 §2.8): how it ended, the route, the times, what was in
/// the bag, the cash collected and the pay lines. Every amount is the
/// server's; no customer personal data is shown (locality only).
class HistoryDetailScreen extends ConsumerWidget {
  const HistoryDetailScreen({required this.taskId, super.key});

  final int taskId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final detail = ref.watch(taskHistoryDetailProvider(taskId));
    return Scaffold(
      backgroundColor: MoneyStyle.page,
      appBar: MoneyStyle.appBar(title: Text(l10n.historyDetailTitle)),
      body: switch (detail) {
        AsyncData(:final value) => _Detail(detail: value),
        AsyncError(:final error) => Center(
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
                  riderApiErrorMessage(context, ApiError.from(error)),
                  key: const Key('history-detail-error'),
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodyLarge
                      ?.copyWith(color: MoneyStyle.ink),
                ),
                const SizedBox(height: 16),
                FilledButton(
                  key: const Key('history-detail-retry'),
                  style: MoneyStyle.primaryButton,
                  onPressed: () =>
                      ref.invalidate(taskHistoryDetailProvider(taskId)),
                  child: Text(l10n.retry),
                ),
              ],
            ),
          ),
        ),
        _ => const Center(
          child: CircularProgressIndicator(color: MoneyStyle.brandGreen),
        ),
      },
    );
  }
}

class _Detail extends StatelessWidget {
  const _Detail({required this.detail});

  final TaskHistoryDetail detail;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final entry = detail.entry;
    final times = <(String, DateTime?)>[
      (l10n.historyAssignedAt, detail.assignedAt),
      (l10n.historyPickedUpAt, detail.pickedUpAt),
      (l10n.historyDeliveredAt, detail.deliveredAt),
      (l10n.historyFailedAt, detail.failedAt),
      (l10n.historyReturnedAt, detail.returnedAt),
      (l10n.historyCancelledAt, detail.cancelledAt),
    ];
    final shownTimes = [
      for (final (label, at) in times)
        if (at != null) (label, at),
    ];
    final body = theme.textTheme.bodyLarge?.copyWith(color: MoneyStyle.ink);
    final secondary = theme.textTheme.bodyMedium?.copyWith(
      color: MoneyStyle.inkSecondary,
    );
    final heading = theme.textTheme.titleMedium?.copyWith(
      color: MoneyStyle.ink,
      fontWeight: FontWeight.w800,
    );
    return SingleChildScrollView(
      key: const Key('history-detail'),
      padding: const EdgeInsets.fromLTRB(
        MoneyStyle.pad,
        16,
        MoneyStyle.pad,
        MoneyStyle.sectionGap,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // How it ended and the route.
          MoneyCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  l10n.taskOrderNumber(entry.orderNumber),
                  style: theme.textTheme.titleLarge?.copyWith(
                    color: MoneyStyle.ink,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 6),
                Align(
                  alignment: AlignmentDirectional.centerStart,
                  child: HistoryStatusLabel(
                    status: entry.status,
                    textKey: const Key('history-detail-status'),
                    style: theme.textTheme.titleMedium,
                  ),
                ),
                if (detail.failReason case final reason?)
                  Padding(
                    padding: const EdgeInsets.only(top: 4),
                    child: Text(
                      failReasonText(l10n, reason),
                      key: const Key('history-detail-fail-reason'),
                      style: body,
                    ),
                  ),
                const SizedBox(height: 12),
                Text(
                  l10n.historyRoute(entry.storeName, entry.dropLocality),
                  style: body?.copyWith(fontWeight: FontWeight.w600),
                ),
                if (entry.distanceKm != null)
                  Text(distanceText(l10n, entry.distanceKm), style: secondary),
              ],
            ),
          ),
          if (shownTimes.isNotEmpty)
            MoneyCard(
              child: Column(
                children: [
                  for (final (label, at) in shownTimes)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 4),
                      child: LabelValueRow(
                        label: Text(label, style: secondary),
                        value: Text(
                          istDateTime(context, at),
                          textAlign: TextAlign.end,
                          style: body?.copyWith(fontWeight: FontWeight.w600),
                        ),
                      ),
                    ),
                ],
              ),
            ),
          MoneyCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(l10n.historyItems(detail.itemCount), style: heading),
                const SizedBox(height: 6),
                for (final item in detail.items)
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: 2),
                    child: Text(
                      [
                        '${item.quantity} × ${item.name}',
                        if (item.unit != null) item.unit!,
                      ].join(' · '),
                      style: body,
                    ),
                  ),
              ],
            ),
          ),
          MoneyCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  switch (detail.paymentType) {
                    PaymentType.cod => l10n.historyPaymentCod,
                    PaymentType.prepaid when detail.payLater =>
                      l10n.historyPaymentPayLater,
                    PaymentType.prepaid => l10n.historyPaymentPrepaid,
                    PaymentType.unknown => l10n.historyPaymentUnknown,
                  },
                  key: const Key('history-detail-payment'),
                  style: heading,
                ),
                if (detail.codCollected case final collected?) ...[
                  const SizedBox(height: 8),
                  MoneyPill(
                    color: MoneyStyle.cream,
                    child: Text(
                      l10n.historyCodCollected(formatRupees(collected)),
                      key: const Key('history-detail-cod'),
                      style: theme.textTheme.titleMedium?.copyWith(
                        color: MoneyStyle.onYellow,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
          if (detail.earningsTotal case final total?)
            MoneyCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      Expanded(child: Text(l10n.historyEarned, style: heading)),
                      const SizedBox(width: 8),
                      Flexible(
                        child: MoneyPill(
                          color: MoneyStyle.yellow,
                          child: Text(
                            formatRupees(total),
                            key: const Key('history-detail-earned'),
                            style: theme.textTheme.titleMedium?.copyWith(
                              color: MoneyStyle.onYellow,
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                  if (detail.earningLines.isNotEmpty) const SizedBox(height: 8),
                  for (final line in detail.earningLines)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 3),
                      child: Row(
                        children: [
                          Expanded(
                            child: Text(
                              [
                                earningTypeText(l10n, line.type),
                                if (line.note != null) line.note!,
                              ].join(' · '),
                              style: secondary,
                            ),
                          ),
                          const SizedBox(width: 8),
                          Text(
                            formatRupees(line.amount),
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: line.amount.trim().startsWith('-')
                                  ? MoneyStyle.danger
                                  : MoneyStyle.ink,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ],
                      ),
                    ),
                ],
              ),
            ),
          const SizedBox(height: MoneyStyle.sectionGap - MoneyStyle.itemGap),
          OutlinedButton.icon(
            key: const Key('history-detail-help'),
            style: MoneyStyle.secondaryButton,
            onPressed: () => context.push(
              Routes.newTicket(
                topic: RiderTicketTopic.task.code,
                taskId: detail.entry.taskId,
                label: detail.entry.orderNumber,
              ),
            ),
            icon: const Icon(Icons.support_agent),
            label: Text(l10n.historyGetHelp),
          ),
        ],
      ),
    );
  }
}

/// The failed-delivery reason, as the rider chose it.
String failReasonText(AppLocalizations l10n, FailReason reason) =>
    switch (reason) {
      FailReason.notReachable => l10n.failNotReachable,
      FailReason.refused => l10n.failRefused,
      FailReason.wrongAddress => l10n.failWrongAddress,
      FailReason.other => l10n.failOther,
    };
