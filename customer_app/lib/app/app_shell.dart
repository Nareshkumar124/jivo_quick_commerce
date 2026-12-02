import 'dart:math';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../features/cart/presentation/cart_bar.dart';
import '../l10n/generated/app_localizations.dart';
import 'theme.dart';

/// The bottom tabs (`03 §1`): Home and Account. The floating cart bar sits
/// above them on the shopping tabs.
///
/// The Categories tab is hidden (user, 2026-11-25). Its router branch (1)
/// stays, so `/categories` still opens; the bar then marks Home. To bring
/// the tab back, add branch 1 to [_tabBranches] and a [_TabItem] for it.
///
/// "Order again" left the bar (user, 2026-12-02): it is a screen pushed over
/// Home (`/home/order-again`), opened from Home's quick action.
class AppShell extends StatelessWidget {
  const AppShell({required this.shell, super.key});

  /// Router branch index of the Account tab.
  static const accountTab = 2;

  /// The router branch behind each visible tab, in bar order.
  static const _tabBranches = [0, accountTab];

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    // A hidden branch (Categories) marks Home.
    final selected = max(0, _tabBranches.indexOf(shell.currentIndex));
    void select(int index) {
      final branch = _tabBranches[index];
      shell.goBranch(branch, initialLocation: branch == shell.currentIndex);
    }

    return Scaffold(
      // Shows in the bar's rounded top corners; matches the pages.
      backgroundColor: context.customerColors.pageBackground,
      body: shell,
      bottomNavigationBar: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          // The tab bar below takes the system inset, not the cart bar.
          if (shell.currentIndex != accountTab)
            MediaQuery.removePadding(
              context: context,
              removeBottom: true,
              child: const CartBar(),
            ),
          CustomerTabBar(
            selectedIndex: selected,
            onSelected: select,
            items: [
              CustomerTabItem(
                icon: Icons.home_outlined,
                selectedIcon: Icons.home_rounded,
                label: l10n.tabHome,
              ),
              CustomerTabItem(
                icon: Icons.person_outline_rounded,
                selectedIcon: Icons.person_rounded,
                label: l10n.tabAccount,
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// One destination of [CustomerTabBar].
@immutable
class CustomerTabItem {
  const CustomerTabItem({
    required this.icon,
    required this.selectedIcon,
    required this.label,
  });

  final IconData icon;
  final IconData selectedIcon;
  final String label;
}

/// The Home v3 bottom bar (2026-12-02): white, rounded top corners and a
/// soft green-tinted shadow. The selected tab sits on a mint pill with a
/// filled brand-green icon and label; the others use muted line icons.
class CustomerTabBar extends StatelessWidget {
  const CustomerTabBar({
    required this.items,
    required this.selectedIndex,
    required this.onSelected,
    super.key,
  });

  final List<CustomerTabItem> items;
  final int selectedIndex;
  final ValueChanged<int> onSelected;

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    const radius = Radius.circular(24);
    return DecoratedBox(
      key: const Key('customer-tab-bar'),
      decoration: BoxDecoration(
        color: cc.cardSurface,
        borderRadius: const BorderRadius.vertical(top: radius),
        boxShadow: [
          BoxShadow(
            color: cc.greenShadow,
            blurRadius: 24,
            offset: const Offset(0, -4),
          ),
        ],
      ),
      // Transparent Material so the tab ink shows on the white bar.
      child: Material(
        type: MaterialType.transparency,
        child: SafeArea(
          top: false,
          child: MediaQuery.withClampedTextScaling(
            maxScaleFactor: 1.3,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
              child: Semantics(
                container: true,
                explicitChildNodes: true,
                child: Row(
                  children: [
                    for (var i = 0; i < items.length; i++)
                      Expanded(
                        child: _TabButton(
                          item: items[i],
                          selected: i == selectedIndex,
                          onTap: () => onSelected(i),
                        ),
                      ),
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

class _TabButton extends StatelessWidget {
  const _TabButton({
    required this.item,
    required this.selected,
    required this.onTap,
  });

  final CustomerTabItem item;
  final bool selected;
  final VoidCallback onTap;

  static const _duration = Duration(milliseconds: 200);

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    final color = selected ? cc.brandGreen : cc.inkMuted;
    return Semantics(
      button: true,
      selected: selected,
      label: item.label,
      excludeSemantics: true,
      // No tooltip: the label is always visible, and the home header
      // already has an "Account" tooltip.
      child: InkWell(
        onTap: onTap,
        customBorder: const StadiumBorder(),
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 52),
          child: Center(
            child: AnimatedContainer(
              duration: _duration,
              curve: Curves.easeOutCubic,
              padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
              decoration: ShapeDecoration(
                color: selected ? cc.mintTint : cc.mintTint.withAlpha(0),
                shape: const StadiumBorder(),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  AnimatedSwitcher(
                    duration: _duration,
                    transitionBuilder: (child, animation) => ScaleTransition(
                      scale: Tween(begin: 0.8, end: 1.0).animate(animation),
                      child: FadeTransition(opacity: animation, child: child),
                    ),
                    child: Icon(
                      selected ? item.selectedIcon : item.icon,
                      key: ValueKey(selected),
                      size: 24,
                      color: color,
                    ),
                  ),
                  const SizedBox(width: 8),
                  Flexible(
                    child: AnimatedDefaultTextStyle(
                      duration: _duration,
                      style: TextStyle(
                        fontFamily: customerFontFamily,
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                        color: color,
                      ),
                      child: Text(
                        item.label,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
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
