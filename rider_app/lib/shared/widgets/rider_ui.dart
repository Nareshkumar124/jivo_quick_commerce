import 'package:flutter/material.dart';

import '../../app/theme.dart';

/// Redesign building blocks (2026-12-02). See `lib/app/README_style.md`.

/// A rounded tinted square with an icon in it (the "icon well").
class RiderIconWell extends StatelessWidget {
  const RiderIconWell({
    super.key,
    required this.icon,
    required this.background,
    required this.foreground,
    this.size = 44,
    this.iconSize = 24,
  });

  final IconData icon;
  final Color background;
  final Color foreground;
  final double size;
  final double iconSize;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(RiderShape.buttonRadius),
      ),
      child: Icon(icon, color: foreground, size: iconSize),
    ),
  );
}

/// A white 22 dp card with the soft green shadow and 20 dp padding.
class RiderCard extends StatelessWidget {
  const RiderCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(RiderShape.screenPadding),
  });

  final Widget child;
  final EdgeInsetsGeometry padding;

  /// A [Material] (not a DecoratedBox), so ListTiles and InkWells inside
  /// show their ink splashes.
  @override
  Widget build(BuildContext context) {
    final colors = RiderColors.of(context);
    return Material(
      color: colors.card,
      elevation: 2,
      shadowColor: colors.greenShadow,
      borderRadius: BorderRadius.circular(RiderShape.cardRadius),
      clipBehavior: Clip.antiAlias,
      child: Padding(padding: padding, child: child),
    );
  }
}

/// A bold section heading ("Today", "Your records").
class RiderSectionTitle extends StatelessWidget {
  const RiderSectionTitle(this.text, {super.key, this.trailing});

  final String text;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 10),
    child: Row(
      children: [
        Expanded(
          child: Text(
            text,
            style: Theme.of(context).textTheme.titleMedium?.copyWith(
              fontWeight: FontWeight.w800,
              color: RiderColors.of(context).textPrimary,
            ),
          ),
        ),
        ?trailing,
      ],
    ),
  );
}

/// The deep-green bar pinned at the bottom of a screen holding its one
/// primary action (rounded top corners).
class RiderBottomActionBar extends StatelessWidget {
  const RiderBottomActionBar({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: BoxDecoration(
      color: RiderColors.of(context).deepGreen,
      borderRadius: const BorderRadius.vertical(
        top: Radius.circular(RiderShape.cardRadius),
      ),
    ),
    child: SafeArea(top: false, child: child),
  );
}
