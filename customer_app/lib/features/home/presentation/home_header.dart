import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/formatting/eta_format.dart';
import '../../../shared/widgets/product_image.dart';
import '../../catalog/domain/catalog_models.dart';
import '../../location/domain/delivery_location.dart';
import '../../location/presentation/delivery_controller.dart';
import '../../location/presentation/location_options.dart';
import '../../notifications/presentation/inbox_screen.dart'
    show inboxUnreadProvider;
import 'home_copy.dart';

/// The home header (home v3, 2026-12-02): deep green with soft circles
/// top right; "Deliver to" and the address (opens the address switcher),
/// the notifications and account buttons, the headline with the store's
/// real ETA in yellow, and the white search field. It paints under the
/// status bar and adds the top inset itself. [bottomPadding] is the space
/// under the search field (smaller when the live order card follows).
class HomeHeader extends ConsumerWidget {
  const HomeHeader({
    required this.delivery,
    this.bottomPadding = CustomerShape.sectionGap,
    super.key,
  });

  final DeliveryState delivery;
  final double bottomPadding;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final location = delivery.location;
    final serviceability = delivery.serviceability;
    final eta = serviceability?.etaMinutes;
    // Why there is no ETA, when there is none.
    final (String? status, _Tone tone) = switch ((location, serviceability)) {
      (null, _) => (null, _Tone.neutral),
      (_, null) => (l10n.checkingDelivery, _Tone.neutral),
      (_, Serviceability(serviceable: false)) => (
        l10n.notDeliveringHere,
        _Tone.warning,
      ),
      (_, Serviceability(storeClosed: true)) => (
        l10n.storeClosedHeadline,
        _Tone.warning,
      ),
      _ => (null, _Tone.neutral),
    };
    final showEta =
        eta != null &&
        serviceability != null &&
        serviceability.serviceable &&
        !serviceability.storeClosed;
    final address = location == null
        ? l10n.selectLocation
        : [location.title, ?location.subtitle].join(' · ');
    final unread = ref.watch(inboxUnreadProvider).value ?? 0;
    final copy = ref.watch(homeCopyProvider);
    final top = MediaQuery.paddingOf(context).top;

    final headline = Text.rich(
      key: const Key('home-headline'),
      TextSpan(
        children: [
          TextSpan(text: copy.headline ?? l10n.homeHeadlineLead),
          if (showEta) ...[
            const TextSpan(text: ' '),
            TextSpan(
              text: l10n.homeHeadlineEta(formatDeliveryPromise(l10n, eta)),
              style: TextStyle(color: cc.yellow),
            ),
          ],
        ],
      ),
      style: theme.textTheme.headlineSmall?.copyWith(
        color: Colors.white,
        fontWeight: FontWeight.w800,
        height: 1.2,
        letterSpacing: -0.4,
      ),
    );

    // A dark header: light status-bar icons.
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: customerSystemUiStyle.copyWith(statusBarColor: Colors.transparent),
      child: ColoredBox(
        key: const Key('home-header'),
        color: cc.deepGreen,
        child: Stack(
          clipBehavior: Clip.hardEdge,
          children: [
            // Decorative circles, top right.
            Positioned(
              top: top - 70,
              right: -90,
              child: ExcludeSemantics(
                child: _Circle(
                  size: 260,
                  color: cc.brandGreen.withValues(alpha: 0.35),
                ),
              ),
            ),
            Positioned(
              top: top - 40,
              right: -50,
              child: ExcludeSemantics(
                child: _Circle(
                  size: 170,
                  color: cc.brandGreen.withValues(alpha: 0.45),
                ),
              ),
            ),
            Padding(
              padding: EdgeInsets.fromLTRB(
                CustomerShape.screenPadding,
                top + JivoSpacing.md,
                CustomerShape.screenPadding - 4,
                bottomPadding,
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: _AddressButton(
                          location: location,
                          address: address,
                          status: status,
                          tone: tone,
                        ),
                      ),
                      const SizedBox(width: JivoSpacing.sm),
                      _RoundIconButton(
                        key: const Key('home-notifications'),
                        tooltip: l10n.notificationsTitle,
                        semanticsValue: unread > 0
                            ? l10n.notificationsUnreadCount(unread)
                            : null,
                        icon: Icons.notifications_none_rounded,
                        background: Colors.white.withValues(alpha: 0.12),
                        foreground: Colors.white,
                        dot: unread > 0 ? cc.yellow : null,
                        onPressed: () => context.push(Routes.notifications),
                      ),
                      const SizedBox(width: JivoSpacing.sm),
                      _RoundIconButton(
                        key: const Key('home-account'),
                        tooltip: l10n.accountTitle,
                        icon: Icons.person_outline_rounded,
                        background: cc.yellow,
                        foreground: cc.onYellow,
                        onPressed: () => context.go(Routes.account),
                      ),
                    ],
                  ),
                  const SizedBox(height: JivoSpacing.lg),
                  Semantics(header: true, child: headline),
                  const SizedBox(height: JivoSpacing.lg),
                  HomeSearchBar(hint: copy.searchHint ?? l10n.homeSearchHint),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Circle extends StatelessWidget {
  const _Circle({required this.size, required this.color});

  final double size;
  final Color color;

  @override
  Widget build(BuildContext context) => Container(
    width: size,
    height: size,
    decoration: BoxDecoration(color: color, shape: BoxShape.circle),
  );
}

/// "Deliver to" over the address with a chevron; opens the address
/// switcher (or the location screen without a location). A small status
/// pill says why there is no ETA (checking, not delivering, store closed).
class _AddressButton extends StatelessWidget {
  const _AddressButton({
    required this.location,
    required this.address,
    required this.status,
    required this.tone,
  });

  final DeliveryLocation? location;
  final String address;
  final String? status;
  final _Tone tone;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final status = this.status;
    return Semantics(
      button: true,
      hint: l10n.changeLocationSemantics,
      child: InkWell(
        key: const Key('home-address'),
        borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
        onTap: () => location == null
            ? context.push(Routes.location)
            : showAddressSwitcher(context),
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: kJivoMinTouchTarget),
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 2),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Wrap(
                  spacing: JivoSpacing.sm,
                  runSpacing: 2,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    if (location != null)
                      Text(
                        l10n.deliverTo,
                        style: theme.textTheme.labelMedium?.copyWith(
                          color: cc.mintTint,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    if (status != null) _StatusBadge(text: status, tone: tone),
                  ],
                ),
                const SizedBox(height: 2),
                Row(
                  children: [
                    ExcludeSemantics(
                      child: Icon(
                        Icons.location_on_outlined,
                        size: 18,
                        color: cc.yellow,
                      ),
                    ),
                    const SizedBox(width: 4),
                    Flexible(
                      child: Text(
                        address,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: theme.textTheme.titleMedium?.copyWith(
                          color: Colors.white,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                    const ExcludeSemantics(
                      child: Icon(
                        Icons.keyboard_arrow_down_rounded,
                        size: 22,
                        color: Colors.white,
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// A round 48 dp icon button with a tooltip (its screen-reader label) and
/// an optional unread dot.
class _RoundIconButton extends StatelessWidget {
  const _RoundIconButton({
    required this.tooltip,
    required this.icon,
    required this.background,
    required this.foreground,
    required this.onPressed,
    this.dot,
    this.semanticsValue,
    super.key,
  });

  final String tooltip;
  final IconData icon;
  final Color background;
  final Color foreground;
  final VoidCallback onPressed;
  final Color? dot;
  final String? semanticsValue;

  @override
  Widget build(BuildContext context) => Semantics(
    value: semanticsValue,
    child: Tooltip(
      message: tooltip,
      child: Material(
        color: background,
        shape: const CircleBorder(),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onPressed,
          child: SizedBox.square(
            dimension: kJivoMinTouchTarget,
            child: Stack(
              alignment: Alignment.center,
              children: [
                Icon(icon, color: foreground, size: 24),
                if (dot != null)
                  Positioned(
                    top: 11,
                    right: 12,
                    child: Container(
                      key: const Key('home-unread-dot'),
                      width: 9,
                      height: 9,
                      decoration: BoxDecoration(
                        color: dot,
                        shape: BoxShape.circle,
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

enum _Tone { good, warning, neutral }

/// The ETA (or "Store closed", "Not delivering here") as a small pill.
class _StatusBadge extends StatelessWidget {
  const _StatusBadge({required this.text, required this.tone});

  final String text;
  final _Tone tone;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final cc = context.customerColors;
    final (background, icon, iconColor) = switch (tone) {
      _Tone.good => (cc.softTint, Icons.schedule_rounded, scheme.primary),
      _Tone.warning => (
        cc.warningTint,
        Icons.info_outline_rounded,
        context.jivoColors.warning,
      ),
      _Tone.neutral => (
        scheme.surfaceContainerHigh,
        Icons.schedule_rounded,
        scheme.onSurfaceVariant,
      ),
    };
    return Container(
      key: const Key('home-eta-badge'),
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(JivoRadii.pill),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          ExcludeSemantics(child: Icon(icon, size: 14, color: iconColor)),
          const SizedBox(width: 4),
          Flexible(
            child: Text(
              text,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: theme.textTheme.labelMedium?.copyWith(
                color: tone == _Tone.good
                    ? scheme.onPrimaryContainer
                    : scheme.onSurface,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// A white search field on the deep-green header; opens the search screen.
class HomeSearchBar extends StatelessWidget {
  const HomeSearchBar({required this.hint, super.key});

  final String hint;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cc = context.customerColors;
    return Semantics(
      button: true,
      child: Material(
        color: cc.cardSurface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(CustomerShape.buttonRadius + 4),
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          key: const Key('home-search'),
          onTap: () => context.push(Routes.search),
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 52),
            child: Padding(
              padding: const EdgeInsets.symmetric(
                horizontal: JivoSpacing.lg,
                vertical: JivoSpacing.sm,
              ),
              child: Row(
                children: [
                  Icon(Icons.search_rounded, color: cc.brandGreen),
                  const SizedBox(width: JivoSpacing.md),
                  Expanded(
                    child: Text(
                      hint,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: theme.textTheme.bodyLarge?.copyWith(
                        color: cc.inkMuted,
                        fontWeight: FontWeight.w500,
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

/// A section title in bold ink with an optional green "See all".
class HomeSectionHeader extends StatelessWidget {
  const HomeSectionHeader({required this.title, this.onSeeAll, super.key});

  final String title;
  final VoidCallback? onSeeAll;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cc = context.customerColors;
    return Padding(
      padding: EdgeInsets.fromLTRB(
        CustomerShape.screenPadding,
        CustomerShape.sectionGap,
        onSeeAll == null ? CustomerShape.screenPadding : JivoSpacing.xs,
        onSeeAll == null ? JivoSpacing.md : JivoSpacing.xs,
      ),
      child: Row(
        children: [
          Expanded(
            child: Semantics(
              header: true,
              child: Text(
                title,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: theme.textTheme.titleLarge?.copyWith(
                  color: cc.ink,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -0.3,
                ),
              ),
            ),
          ),
          if (onSeeAll != null)
            TextButton(
              onPressed: onSeeAll,
              style: TextButton.styleFrom(
                foregroundColor: cc.brandGreen,
                padding: const EdgeInsets.symmetric(horizontal: 16),
                textStyle: theme.textTheme.labelLarge?.copyWith(
                  fontWeight: FontWeight.w800,
                ),
              ),
              child: Text(AppLocalizations.of(context).seeAll),
            ),
        ],
      ),
    );
  }
}

/// The top-level categories from `GET /home/` as a compact horizontal row
/// of small image tiles; a tap opens the category's product list.
class HomeCategoryRow extends StatelessWidget {
  const HomeCategoryRow({required this.categories, super.key});

  final List<ProductCategory> categories;

  static const _well = 64.0;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final scale = (MediaQuery.textScalerOf(context).scale(14) / 14).clamp(
      1.0,
      2.0,
    );
    final width = 76 * scale.clamp(1.0, 1.4);
    // Two label lines at the current text size.
    final height = _well + 6 + 2 * 16 * scale + 4;
    return SizedBox(
      key: const Key('home-categories'),
      height: height,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: JivoSpacing.gutter),
        itemCount: categories.length,
        separatorBuilder: (_, _) => const SizedBox(width: JivoSpacing.sm),
        itemBuilder: (context, i) {
          final category = categories[i];
          return SizedBox(
            width: width,
            child: Semantics(
              button: true,
              label: category.name,
              excludeSemantics: true,
              child: InkWell(
                key: ValueKey('home-category-${category.slug}'),
                borderRadius: BorderRadius.circular(JivoRadii.md),
                onTap: () => context.push(Routes.category(category.slug)),
                child: Column(
                  children: [
                    Container(
                      width: _well,
                      height: _well,
                      decoration: BoxDecoration(
                        color: cc.imageWell,
                        borderRadius: BorderRadius.circular(JivoRadii.lg),
                      ),
                      clipBehavior: Clip.antiAlias,
                      padding: const EdgeInsets.all(8),
                      child: ProductImage(
                        url: category.imageUrl,
                        icon: Icons.category_outlined,
                        onWell: true,
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      category.name,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      textAlign: TextAlign.center,
                      style: theme.textTheme.labelMedium?.copyWith(
                        fontWeight: FontWeight.w600,
                        height: 1.2,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}
