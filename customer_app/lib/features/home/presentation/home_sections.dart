import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/repositories.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/formatting/formatters.dart';
import '../../../shared/formatting/eta_format.dart';
import '../../../shared/widgets/product_image.dart';
import '../../../shared/widgets/state_views.dart';
import '../../cart/presentation/add_stepper.dart';
import '../../cart/presentation/cart_controller.dart';
import '../../catalog/domain/catalog_models.dart';
import '../../referral/presentation/referral_controller.dart';
import '../../referral/presentation/referral_screen.dart'
    show referralRewardLabel;
import 'home_copy.dart';

/// Home v3 sections between the header and all products: quick actions,
/// "Your usual", the refer-a-friend banner, and the trust strip at the end.

/// Four tinted tiles: Order again, My orders, Refer, Help.
class HomeQuickActions extends StatelessWidget {
  const HomeQuickActions({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final cc = context.customerColors;
    final actions = [
      (
        key: 'order-again',
        icon: Icons.replay_rounded,
        label: l10n.tabOrderAgain,
        tint: cc.mintTint,
        color: cc.brandGreen,
        go: () => context.go(Routes.orderAgain),
      ),
      (
        key: 'my-orders',
        icon: Icons.local_shipping_outlined,
        label: l10n.myOrders,
        tint: cc.blueTint,
        color: cc.blueInk,
        go: () => context.push(Routes.orders),
      ),
      (
        key: 'refer',
        icon: Icons.card_giftcard_rounded,
        label: l10n.homeQuickRefer,
        tint: cc.creamTint,
        color: cc.amberInk,
        go: () => context.push(Routes.referral),
      ),
      (
        key: 'help',
        icon: Icons.headset_mic_outlined,
        label: l10n.homeQuickHelp,
        tint: cc.peachTint,
        color: cc.peachInk,
        go: () => context.push(Routes.help),
      ),
    ];
    return Padding(
      key: const Key('home-quick-actions'),
      padding: const EdgeInsets.fromLTRB(
        CustomerShape.screenPadding - 4,
        CustomerShape.sectionGap,
        CustomerShape.screenPadding - 4,
        0,
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          for (final a in actions)
            Expanded(
              child: Semantics(
                button: true,
                label: a.label,
                excludeSemantics: true,
                child: InkWell(
                  key: ValueKey('home-action-${a.key}'),
                  borderRadius: BorderRadius.circular(
                    CustomerShape.buttonRadius,
                  ),
                  onTap: a.go,
                  child: Padding(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 4,
                      vertical: 4,
                    ),
                    child: Column(
                      children: [
                        Container(
                          width: 56,
                          height: 56,
                          decoration: BoxDecoration(
                            color: a.tint,
                            borderRadius: BorderRadius.circular(18),
                          ),
                          child: Icon(a.icon, color: a.color, size: 26),
                        ),
                        const SizedBox(height: JivoSpacing.sm),
                        Text(
                          a.label,
                          maxLines: 2,
                          textAlign: TextAlign.center,
                          overflow: TextOverflow.ellipsis,
                          style: Theme.of(context).textTheme.labelLarge
                              ?.copyWith(
                                color: cc.ink,
                                fontWeight: FontWeight.w600,
                                height: 1.2,
                              ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// "Your usual": the product the customer bought last (the first of the
/// home feed's `buy_again`) with Reorder, which adds one carton of its
/// default pack size through the cart controller (the minimum per order
/// and stock limits apply as everywhere). The price is the server's.
class HomeYourUsualCard extends ConsumerWidget {
  const HomeYourUsualCard({required this.product, super.key});

  final CatalogProduct product;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final variant = product.defaultVariant;
    final price = displayRupees(variant.sellingPrice);
    final cartReady = ref.watch(cartAvailableProvider);
    final quantity = ref.watch(
      cartProvider.select((c) => c.quantityOf(variant.id)),
    );
    final pending = ref.watch(
      cartProvider.select((c) => c.isPending(variant.id)),
    );
    final canAdd = cartReady && variant.inStock && !pending;
    final label = ref.watch(homeCopyProvider).yourUsualLabel;

    Future<void> reorder() async {
      final container = ProviderScope.containerOf(context, listen: false);
      final cart = ref.read(cartProvider.notifier);
      await runCartChange(
        context,
        () => cart.setVariantQuantity(
          variant,
          quantity + 1,
          productName: product.name,
        ),
        names: {variant.id: '${product.name} ${variant.name}'},
      );
      if (!context.mounted) return;
      if (container.read(cartProvider).quantityOf(variant.id) > quantity) {
        showMessage(context, l10n.homeReorderAdded);
      }
    }

    final details = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          (label ?? l10n.homeYourUsual).toUpperCase(),
          style: theme.textTheme.labelMedium?.copyWith(
            color: cc.tealButton,
            fontWeight: FontWeight.w800,
            letterSpacing: 0.8,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          product.name,
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
          style: theme.textTheme.titleSmall?.copyWith(
            color: cc.ink,
            fontWeight: FontWeight.w800,
            height: 1.25,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          '${variant.name} · ${l10n.homePerCartonPrice(price)}',
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
          style: theme.textTheme.bodyMedium?.copyWith(color: cc.inkSecondary),
        ),
      ],
    );

    final button = Semantics(
      button: true,
      enabled: canAdd,
      label: l10n.homeReorderSemantics(product.name),
      excludeSemantics: true,
      onTap: canAdd ? reorder : null,
      child: Material(
        color: canAdd ? cc.tealButton : cc.tealButton.withValues(alpha: 0.4),
        borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          key: const Key('home-reorder'),
          onTap: canAdd ? reorder : null,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: kJivoMinTouchTarget),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 18),
              child: Center(
                widthFactor: 1,
                child: pending
                    ? const SizedBox.square(
                        dimension: 16,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : Text(
                        l10n.homeReorder,
                        style: theme.textTheme.labelLarge?.copyWith(
                          color: Colors.white,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
              ),
            ),
          ),
        ),
      ),
    );

    final large = MediaQuery.textScalerOf(context).scale(14) / 14 >= 1.5;
    final image = Container(
      width: 64,
      height: 64,
      decoration: BoxDecoration(
        color: cc.cardSurface,
        borderRadius: BorderRadius.circular(16),
      ),
      clipBehavior: Clip.antiAlias,
      padding: const EdgeInsets.all(6),
      child: ProductImage(
        url: variant.imageUrl ?? product.imageUrl,
        onWell: true,
      ),
    );

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        CustomerShape.screenPadding,
        CustomerShape.sectionGap,
        CustomerShape.screenPadding,
        0,
      ),
      child: Material(
        key: const Key('home-your-usual'),
        color: cc.aquaTint,
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () => context.push(Routes.product(product.slug)),
          child: Padding(
            padding: const EdgeInsets.all(JivoSpacing.md),
            child: LayoutBuilder(
              builder: (context, constraints) =>
                  large || constraints.maxWidth < 300
                  ? Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            image,
                            const SizedBox(width: JivoSpacing.md),
                            Expanded(child: MergeSemantics(child: details)),
                          ],
                        ),
                        const SizedBox(height: JivoSpacing.md),
                        Align(alignment: Alignment.centerLeft, child: button),
                      ],
                    )
                  : Row(
                      children: [
                        image,
                        const SizedBox(width: JivoSpacing.md),
                        Expanded(child: MergeSemantics(child: details)),
                        const SizedBox(width: JivoSpacing.sm),
                        button,
                      ],
                    ),
            ),
          ),
        ),
      ),
    );
  }
}

/// The yellow refer-a-friend banner. The reward comes from the server's
/// referral info ("1 free carton" or "₹90 off"); a generic line until it
/// is known; nothing while the program is paused.
class HomeReferBanner extends ConsumerWidget {
  const HomeReferBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final info = ref.watch(currentReferralProvider).value;
    if (info != null && !info.isEnabled) return const SizedBox.shrink();
    final copy = ref.watch(homeCopyProvider);
    final reward = info == null ? null : referralRewardLabel(l10n, info);
    final headline =
        copy.referTitle ??
        (reward == null
            ? l10n.referralStripGeneric
            : l10n.homeReferHeadline(reward));
    final body =
        copy.referSubtitle ?? (reward == null ? null : l10n.homeReferBody);

    final gift = ExcludeSemantics(
      child: Container(
        width: 84,
        height: 84,
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: 0.3),
          shape: BoxShape.circle,
        ),
        child: Icon(Icons.redeem_rounded, size: 44, color: cc.brandGreen),
      ),
    );

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        CustomerShape.screenPadding,
        CustomerShape.sectionGap,
        CustomerShape.screenPadding,
        0,
      ),
      child: Material(
        key: const Key('home-refer-banner'),
        color: cc.yellow,
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () => context.push(Routes.referral),
          child: Padding(
            padding: const EdgeInsets.all(JivoSpacing.lg),
            child: Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        (copy.referEyebrow ?? l10n.homeReferEyebrow)
                            .toUpperCase(),
                        style: theme.textTheme.labelMedium?.copyWith(
                          color: cc.onYellow,
                          fontWeight: FontWeight.w800,
                          letterSpacing: 0.8,
                        ),
                      ),
                      const SizedBox(height: JivoSpacing.xs),
                      Text(
                        headline,
                        style: theme.textTheme.titleLarge?.copyWith(
                          color: cc.deepGreen,
                          fontWeight: FontWeight.w800,
                          height: 1.2,
                        ),
                      ),
                      if (body != null) ...[
                        const SizedBox(height: JivoSpacing.xs),
                        Text(
                          body,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: cc.onYellow,
                          ),
                        ),
                      ],
                      const SizedBox(height: JivoSpacing.md),
                      ExcludeSemantics(
                        child: DecoratedBox(
                          decoration: BoxDecoration(
                            color: cc.deepGreen,
                            borderRadius: BorderRadius.circular(JivoRadii.pill),
                          ),
                          child: ConstrainedBox(
                            constraints: const BoxConstraints(
                              minHeight: kJivoMinTouchTarget,
                            ),
                            child: Padding(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 20,
                                vertical: 10,
                              ),
                              child: Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Flexible(
                                    child: Text(
                                      copy.referButton ?? l10n.homeReferCta,
                                      style: theme.textTheme.labelLarge
                                          ?.copyWith(
                                            color: Colors.white,
                                            fontWeight: FontWeight.w800,
                                          ),
                                    ),
                                  ),
                                  const SizedBox(width: 6),
                                  const Icon(
                                    Icons.arrow_forward_rounded,
                                    size: 18,
                                    color: Colors.white,
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: JivoSpacing.sm),
                gift,
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// Three promises in a white card: delivery time (the store's ETA), live
/// tracking, cash on delivery.
class HomeTrustStrip extends ConsumerWidget {
  const HomeTrustStrip({required this.etaMinutes, super.key});

  final int? etaMinutes;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final copy = ref.watch(homeCopyProvider);
    final eta = etaMinutes;
    final items = [
      (
        Icons.bolt_rounded,
        cc.boltAmber,
        copy.trustDelivery ??
            (eta == null
                ? l10n.homeTrustDelivery
                : l10n.homeTrustDeliveryMinutes(
                    formatDeliveryPromise(l10n, eta),
                  )),
      ),
      (
        Icons.location_on_outlined,
        cc.blueInk,
        copy.trustTracking ?? l10n.homeTrustTracking,
      ),
      (
        Icons.payments_outlined,
        cc.brandGreen,
        copy.trustCod ?? l10n.homeTrustCod,
      ),
    ];
    return Padding(
      padding: const EdgeInsets.fromLTRB(
        CustomerShape.screenPadding,
        CustomerShape.sectionGap,
        CustomerShape.screenPadding,
        CustomerShape.sectionGap,
      ),
      child: DecoratedBox(
        key: const Key('home-trust-strip'),
        decoration: BoxDecoration(
          color: cc.cardSurface,
          borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
        ),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: JivoSpacing.lg),
          child: IntrinsicHeight(
            child: Row(
              children: [
                for (var i = 0; i < items.length; i++) ...[
                  if (i > 0)
                    VerticalDivider(width: 1, thickness: 1, color: cc.mintTint),
                  Expanded(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 6),
                      child: Column(
                        children: [
                          ExcludeSemantics(
                            child: Icon(
                              items[i].$1,
                              color: items[i].$2,
                              size: 26,
                            ),
                          ),
                          const SizedBox(height: JivoSpacing.sm),
                          Text(
                            items[i].$3,
                            textAlign: TextAlign.center,
                            style: theme.textTheme.labelMedium?.copyWith(
                              color: cc.ink,
                              fontWeight: FontWeight.w700,
                              height: 1.25,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
