import 'package:flutter/material.dart';

import '../../../l10n/app_localizations.dart';
import '../domain/task_rules.dart';
import 'task_style.dart';

/// The plain "what to collect" banner for the orders where cash must NOT
/// be taken ([CodRules]): a staff pay-later order ("Pay later — don't
/// collect cash") or a payment the app cannot read ("Check with support
/// before delivering"). Nothing for prepaid or a normal COD order (those
/// have their own cards).
class CollectionNotice extends StatelessWidget {
  const CollectionNotice({
    required this.collection,
    this.margin = const EdgeInsets.symmetric(vertical: 8),
    super.key,
  });

  final Collection collection;
  final EdgeInsetsGeometry margin;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final bool payLater;
    switch (collection) {
      case Collection.payLater:
        payLater = true;
      case Collection.checkWithSupport:
        payLater = false;
      case Collection.nothing || Collection.cash:
        return const SizedBox.shrink();
    }
    final color = payLater ? TaskPalette.deep : TaskPalette.dangerText;
    final title = payLater ? l10n.payLaterNotice : l10n.paymentCheckWithSupport;
    final detail = payLater ? null : l10n.paymentUnknownDetail;
    final theme = Theme.of(context);
    return Container(
      key: Key(payLater ? 'pay-later-notice' : 'payment-check-support'),
      margin: margin,
      padding: const EdgeInsets.all(16),
      decoration: taskCardDecoration(
        color: payLater ? TaskPalette.mint : TaskPalette.peach,
        shadow: false,
      ),
      child: Row(
        children: [
          TaskIconBadge(
            icon: payLater ? Icons.money_off : Icons.support_agent,
            size: 44,
            background: TaskPalette.card,
            foreground: color,
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: theme.textTheme.titleLarge?.copyWith(
                    fontSize: 20,
                    fontWeight: FontWeight.w800,
                    color: color,
                  ),
                ),
                if (detail != null) ...[
                  const SizedBox(height: 4),
                  Text(
                    detail,
                    style: theme.textTheme.bodyLarge?.copyWith(
                      color: TaskPalette.text,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}
