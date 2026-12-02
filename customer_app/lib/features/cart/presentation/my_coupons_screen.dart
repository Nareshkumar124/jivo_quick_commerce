import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/formatting/formatters.dart';
import '../domain/cart.dart';
import 'cart_texts.dart';

/// The coupon cards of Account > Rewards (`RewardsScreen`, ADR 0002) and
/// the coupon sheet's "For you" label. The screen itself moved to
/// `features/rewards/presentation/rewards_screen.dart`.

/// One coupon: title, copyable code chip, terms, expiry and, when it can't
/// be used now, the server's reason.
class MyCouponCard extends StatelessWidget {
  const MyCouponCard({required this.offer, super.key});

  final CouponOffer offer;

  Future<void> _copy(BuildContext context) async {
    final l10n = AppLocalizations.of(context);
    final messenger = ScaffoldMessenger.of(context);
    await Clipboard.setData(ClipboardData(text: offer.code));
    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(content: Text(l10n.couponCodeCopied(offer.code))),
      );
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final muted = cc.inkSecondary;
    final endsAt = offer.endsAt;
    final minOrder = offer.minOrderValue;
    final showMin = minOrder != null && !isZeroAmount(minOrder);

    return Card(
      key: ValueKey('my-coupon-${offer.code}'),
      margin: EdgeInsets.zero,
      color: cc.cardSurface,
      elevation: 2,
      shadowColor: cc.greenShadow,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
      ),
      child: Padding(
        padding: const EdgeInsets.all(CustomerShape.screenPadding),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (offer.isPersonal) ...[
              CouponForYouLabel(code: offer.code),
              const SizedBox(height: JivoSpacing.xs),
            ],
            Text(
              offer.title,
              style: theme.textTheme.titleMedium?.copyWith(
                color: offer.isEligible ? cc.ink : muted,
                fontWeight: FontWeight.w800,
              ),
            ),
            const SizedBox(height: JivoSpacing.xs),
            Align(
              alignment: AlignmentDirectional.centerStart,
              child: Semantics(
                button: true,
                label: l10n.couponCopySemantics(offer.code),
                excludeSemantics: true,
                child: InkWell(
                  key: ValueKey('my-coupon-copy-${offer.code}'),
                  borderRadius: BorderRadius.circular(JivoRadii.pill),
                  onTap: () => _copy(context),
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(
                      minHeight: kJivoMinTouchTarget,
                    ),
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: JivoSpacing.md,
                        vertical: JivoSpacing.xs,
                      ),
                      decoration: BoxDecoration(
                        color: cc.mintTint,
                        border: Border.all(color: cc.brandGreen),
                        borderRadius: BorderRadius.circular(JivoRadii.pill),
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Flexible(
                            child: Text(
                              offer.code,
                              style: theme.textTheme.titleSmall?.copyWith(
                                fontWeight: FontWeight.w800,
                                letterSpacing: 1,
                                color: cc.brandGreen,
                              ),
                            ),
                          ),
                          const SizedBox(width: JivoSpacing.sm),
                          Icon(
                            Icons.copy_rounded,
                            size: 18,
                            color: cc.brandGreen,
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(height: JivoSpacing.xs),
            Text(
              offer.description,
              style: theme.textTheme.bodyMedium?.copyWith(color: muted),
            ),
            if (showMin)
              Text(
                l10n.couponMinOrder(displayRupees(minOrder)),
                style: theme.textTheme.bodySmall?.copyWith(color: muted),
              ),
            if (endsAt != null)
              Text(
                l10n.couponExpiresOn(formatDate(endsAt)),
                style: theme.textTheme.bodySmall?.copyWith(color: muted),
              ),
            if (!offer.isEligible)
              Padding(
                padding: const EdgeInsets.only(top: JivoSpacing.xs),
                child: Text(
                  couponIneligibleText(l10n, offer),
                  key: ValueKey('my-coupon-problem-${offer.code}'),
                  style: theme.textTheme.labelMedium?.copyWith(
                    color: theme.colorScheme.error,
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// The "For you" tag on a personal coupon.
class CouponForYouLabel extends StatelessWidget {
  const CouponForYouLabel({required this.code, super.key});

  final String code;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cc = context.customerColors;
    return Container(
      key: ValueKey('coupon-for-you-$code'),
      padding: const EdgeInsets.symmetric(
        horizontal: JivoSpacing.md,
        vertical: 3,
      ),
      decoration: BoxDecoration(
        color: cc.creamTint,
        borderRadius: BorderRadius.circular(JivoRadii.pill),
      ),
      child: Text(
        AppLocalizations.of(context).couponForYou,
        style: theme.textTheme.labelMedium?.copyWith(
          color: cc.amberInk,

          fontWeight: FontWeight.w700,
        ),
      ),
    );
  }
}
