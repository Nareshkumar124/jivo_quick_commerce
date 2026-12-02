import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/repositories.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/formatting/formatters.dart';
import '../../../app/theme.dart';
import 'cart_controller.dart';

/// The floating cart bar: "2 items" over "₹348", and View cart (`03 §1`). Hidden
/// while the cart is empty. The amount is the server's item total, shown
/// only when the server sends it; the app never adds prices up.
class CartBar extends ConsumerWidget {
  const CartBar({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (!ref.watch(cartAvailableProvider)) return const SizedBox.shrink();
    final snapshot = ref.watch(cartProvider.select((c) => c.snapshot));
    if (snapshot.isEmpty) return const SizedBox.shrink();
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final count = l10n.cartItems(snapshot.itemCount);
    final total = formatRupeesOrNull(snapshot.itemTotal);
    final summary = [count, ?total].join(' · ');

    // From 1.5x text the summary and "View cart" no longer fit on one
    // line on a 360 dp phone: the pill moves under the summary.
    final stacked = MediaQuery.textScalerOf(context).scale(14) / 14 >= 1.5;
    // Home v3: the count over the server's total, white on deep green.
    final summaryText = Expanded(
      child: Semantics(
        label: summary,
        excludeSemantics: true,
        child: Column(
          key: const Key('cart-bar-summary'),
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(
              count,
              style: theme.textTheme.labelMedium?.copyWith(
                color: cc.mintTint,
                fontWeight: FontWeight.w600,
              ),
            ),
            if (total != null)
              Text(
                total,
                style: theme.textTheme.titleMedium?.copyWith(
                  color: Colors.white,
                  fontWeight: FontWeight.w800,
                  fontFeatures: const [FontFeature.tabularFigures()],
                ),
              ),
          ],
        ),
      ),
    );
    final pill = DecoratedBox(
      decoration: BoxDecoration(
        color: cc.yellow,
        borderRadius: BorderRadius.circular(JivoRadii.pill),
      ),
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 44),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(18, 10, 12, 10),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Flexible(
                child: Text(
                  l10n.viewCart,
                  style: theme.textTheme.labelLarge?.copyWith(
                    color: cc.onYellow,
                    fontSize: 15,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
              Icon(Icons.chevron_right_rounded, size: 20, color: cc.onYellow),
            ],
          ),
        ),
      ),
    );

    return SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(
          JivoSpacing.gutter,
          JivoSpacing.sm,
          JivoSpacing.gutter,
          JivoSpacing.sm,
        ),
        child: Material(
          key: const Key('cart-bar'),
          // Home v3 (2026-12-02): deep green with a yellow pill.
          color: cc.deepGreen,
          elevation: 4,
          shadowColor: cc.greenShadow,
          borderRadius: BorderRadius.circular(CustomerShape.cardRadius - 4),
          child: InkWell(
            borderRadius: BorderRadius.circular(CustomerShape.cardRadius - 4),
            onTap: () => context.push(Routes.cart),
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 56),
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: JivoSpacing.lg,
                  vertical: JivoSpacing.sm,
                ),
                child: stacked
                    ? Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Row(children: [summaryText]),
                          const SizedBox(height: JivoSpacing.sm),
                          Align(alignment: Alignment.centerRight, child: pill),
                        ],
                      )
                    : Row(
                        children: [
                          summaryText,
                          const SizedBox(width: JivoSpacing.sm),
                          pill,
                        ],
                      ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
