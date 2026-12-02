import 'package:flutter/material.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/theme.dart';

/// Home v3 look (design "Customer app – Home", 2026-12-02) for the order
/// screens: My orders, the order detail, tracking, rating and their sheets.
/// Styles only; every screen keeps its own data and actions.
///
/// On a mint page (#F3F7F1): white cards (radius 22) with a soft green
/// shadow, brand-green buttons (radius 14), pill chips, ink text.
ThemeData orderPageTheme(ThemeData base) {
  final light = lightPageTheme(base);
  final c = light.extension<CustomerColors>() ?? const CustomerColors();
  final s = light.colorScheme;
  final buttonShape = RoundedRectangleBorder(
    borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
  );
  const label = TextStyle(
    fontFamily: customerFontFamily,
    fontSize: 16,
    fontWeight: FontWeight.w800,
  );
  return light.copyWith(
    scaffoldBackgroundColor: c.pageBackground,
    canvasColor: c.pageBackground,
    appBarTheme: light.appBarTheme.copyWith(
      backgroundColor: c.pageBackground,
      surfaceTintColor: Colors.transparent,
      scrolledUnderElevation: 0,
      foregroundColor: c.ink,
      titleTextStyle: light.appBarTheme.titleTextStyle?.copyWith(
        color: c.ink,
        fontWeight: FontWeight.w800,
      ),
    ),
    cardTheme: light.cardTheme.copyWith(
      color: c.cardSurface,
      surfaceTintColor: Colors.transparent,
      elevation: 4,
      shadowColor: c.greenShadow,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: c.brandGreen,
        foregroundColor: Colors.white,
        disabledBackgroundColor: s.surfaceContainerHighest,
        disabledForegroundColor: s.onSurfaceVariant,
        minimumSize: const Size(64, 52),
        elevation: 0,
        shape: buttonShape,
        textStyle: label,
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: c.brandGreen,
        backgroundColor: c.cardSurface,
        minimumSize: const Size(64, 52),
        side: BorderSide(color: c.mintTint, width: 1.5),
        shape: buttonShape,
        textStyle: label,
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: c.brandGreen,
        minimumSize: const Size(48, 48),
        shape: buttonShape,
        textStyle: label.copyWith(fontSize: 14),
      ),
    ),
    chipTheme: light.chipTheme.copyWith(
      shape: const StadiumBorder(),
      backgroundColor: c.cardSurface,
      selectedColor: c.mintTint,
    ),
    bottomSheetTheme: light.bottomSheetTheme.copyWith(
      backgroundColor: c.pageBackground,
      surfaceTintColor: Colors.transparent,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(
          top: Radius.circular(CustomerShape.cardRadius),
        ),
      ),
    ),
    dialogTheme: light.dialogTheme.copyWith(
      backgroundColor: c.cardSurface,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
      ),
    ),
    dividerTheme: DividerThemeData(color: c.mintTint, thickness: 1),
    radioTheme: RadioThemeData(
      fillColor: WidgetStateProperty.resolveWith(
        (states) =>
            states.contains(WidgetState.selected) ? c.brandGreen : c.inkMuted,
      ),
    ),
  );
}

/// Wraps a screen (or sheet) in [orderPageTheme].
class OrderPageTheme extends StatelessWidget {
  const OrderPageTheme({required this.child, super.key});

  final Widget child;

  @override
  Widget build(BuildContext context) =>
      Theme(data: orderPageTheme(Theme.of(context)), child: child);
}

/// A white home-style card: radius 22, soft green shadow, 16 padding.
class OrderCard extends StatelessWidget {
  const OrderCard({
    required this.child,
    this.padding = const EdgeInsets.all(JivoSpacing.lg),
    this.color,
    this.side = BorderSide.none,
    super.key,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;

  /// A tinted card instead of white (notices): flat, no shadow.
  final Color? color;
  final BorderSide side;

  @override
  Widget build(BuildContext context) {
    final c = context.customerColors;
    // A Material (not a DecoratedBox) so list tiles and ink inside paint.
    return Material(
      color: color ?? c.cardSurface,
      elevation: color == null ? 4 : 0,
      shadowColor: c.greenShadow,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
        side: side,
      ),
      clipBehavior: Clip.antiAlias,
      child: Padding(padding: padding, child: child),
    );
  }
}

/// A rounded, tinted square behind an icon (home's quick-action wells).
/// Decorative: the text next to it carries the meaning.
class OrderIconWell extends StatelessWidget {
  const OrderIconWell({
    required this.icon,
    this.background,
    this.foreground,
    this.size = 44,
    super.key,
  });

  final IconData icon;
  final Color? background;
  final Color? foreground;
  final double size;

  @override
  Widget build(BuildContext context) {
    final c = context.customerColors;
    return ExcludeSemantics(
      child: Container(
        width: size,
        height: size,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: background ?? c.mintTint,
          borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
        ),
        child: Icon(icon, size: size * 0.5, color: foreground ?? c.brandGreen),
      ),
    );
  }
}

/// A section heading in home's style ("Items", "Bill details", …).
class OrderSectionTitle extends StatelessWidget {
  const OrderSectionTitle(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => Semantics(
    header: true,
    child: Text(
      text,
      style: Theme.of(context).textTheme.titleMedium?.copyWith(
        color: context.customerColors.ink,
        fontWeight: FontWeight.w800,
      ),
    ),
  );
}
