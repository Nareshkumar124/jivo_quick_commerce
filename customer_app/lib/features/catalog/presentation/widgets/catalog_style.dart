import 'package:flutter/material.dart';

import '../../../../app/theme.dart';

/// Home v3 look (design 2026-12-02) for the catalog and search screens:
/// styles only, built from [CustomerColors] and [CustomerShape].

/// The light app bar on the page colour, with a bold ink title.
PreferredSizeWidget catalogAppBar(
  BuildContext context, {
  Widget? title,
  List<Widget>? actions,
  double? titleSpacing,
}) {
  final cc = context.customerColors;
  return AppBar(
    backgroundColor: cc.pageBackground,
    surfaceTintColor: Colors.transparent,
    scrolledUnderElevation: 0,
    foregroundColor: cc.ink,
    titleSpacing: titleSpacing,
    title: title == null
        ? null
        : DefaultTextStyle.merge(
            style: TextStyle(
              color: cc.ink,
              fontWeight: FontWeight.w800,
              fontSize: 20,
            ),
            child: title,
          ),
    actions: [...?actions, const SizedBox(width: 8)],
  );
}

/// A round 44 dp search button for app bars (tooltip = semantics label).
class CatalogSearchAction extends StatelessWidget {
  const CatalogSearchAction({
    required this.tooltip,
    required this.onPressed,
    super.key,
  });

  final String tooltip;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    return IconButton(
      tooltip: tooltip,
      style: IconButton.styleFrom(
        backgroundColor: cc.cardSurface,
        foregroundColor: cc.brandGreen,
        minimumSize: const Size.square(CustomerShape.minTap),
      ),
      icon: const Icon(Icons.search_rounded),
      onPressed: onPressed,
    );
  }
}

/// White card, radius 22, soft green-tinted shadow.
BoxDecoration catalogCardDecoration(BuildContext context) {
  final cc = context.customerColors;
  return BoxDecoration(
    color: cc.cardSurface,
    borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
    boxShadow: [
      BoxShadow(
        color: cc.greenShadow,
        blurRadius: 18,
        offset: const Offset(0, 6),
      ),
    ],
  );
}

/// A white card with the standard inner padding.
class CatalogCard extends StatelessWidget {
  const CatalogCard({
    required this.child,
    this.padding = const EdgeInsets.all(16),
    super.key,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: catalogCardDecoration(context),
    child: Padding(padding: padding, child: child),
  );
}

/// The tinted wells (mint, aqua, blue, cream, peach), cycled by index.
Color catalogTint(BuildContext context, int index) {
  final cc = context.customerColors;
  final tints = [
    cc.mintTint,
    cc.aquaTint,
    cc.blueTint,
    cc.creamTint,
    cc.peachTint,
  ];
  return tints[index % tints.length];
}

/// A section heading in ink, bold.
TextStyle? catalogHeadingStyle(BuildContext context) => Theme.of(context)
    .textTheme
    .titleMedium
    ?.copyWith(color: context.customerColors.ink, fontWeight: FontWeight.w800);
