import 'package:flutter/material.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/theme.dart';

/// Home v3 look (design "Customer app – Home", 2026-12-02) for the cart and
/// checkout screens: the mint page background, white cards with radius 22
/// and a soft green-tinted shadow, brand-green buttons with radius 14 and
/// Home's ink colours. Styles only; built on [lightPageTheme].
ThemeData cartFlowTheme(ThemeData base) {
  final t = lightPageTheme(base);
  final c = t.extension<CustomerColors>() ?? const CustomerColors();
  final s = t.colorScheme;
  final ink = IconThemeData(color: c.ink, size: 24);
  final buttonShape = RoundedRectangleBorder(
    borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
  );
  final green = FilledButton.styleFrom(
    backgroundColor: c.brandGreen,
    foregroundColor: Colors.white,
    disabledBackgroundColor: s.surfaceContainerHighest,
    disabledForegroundColor: s.onSurfaceVariant,
    minimumSize: const Size(64, 52),
    elevation: 0,
    shape: buttonShape,
    textStyle: const TextStyle(
      fontFamily: customerFontFamily,
      fontSize: 16,
      fontWeight: FontWeight.w800,
    ),
  );
  return t.copyWith(
    scaffoldBackgroundColor: c.pageBackground,
    colorScheme: s.copyWith(primary: c.brandGreen, onSurface: c.ink),
    appBarTheme: t.appBarTheme.copyWith(
      backgroundColor: c.pageBackground,
      surfaceTintColor: Colors.transparent,
      foregroundColor: c.ink,
      elevation: 0,
      scrolledUnderElevation: 0,
      titleTextStyle: t.appBarTheme.titleTextStyle?.copyWith(
        color: c.ink,
        fontWeight: FontWeight.w800,
      ),
      iconTheme: ink,
      actionsIconTheme: ink,
    ),
    cardTheme: t.cardTheme.copyWith(
      color: c.cardSurface,
      elevation: 2,
      shadowColor: c.greenShadow,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
      ),
    ),
    listTileTheme: t.listTileTheme.copyWith(
      iconColor: c.brandGreen,
      textColor: c.ink,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(style: green),
    elevatedButtonTheme: ElevatedButtonThemeData(style: green),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: c.brandGreen,
        minimumSize: const Size(64, 48),
        side: BorderSide(color: c.brandGreen),
        shape: buttonShape,
        textStyle: const TextStyle(
          fontFamily: customerFontFamily,
          fontSize: 15,
          fontWeight: FontWeight.w700,
        ),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: c.brandGreen,
        minimumSize: const Size(48, CustomerShape.minTap),
        shape: buttonShape,
        textStyle: const TextStyle(
          fontFamily: customerFontFamily,
          fontWeight: FontWeight.w700,
        ),
      ),
    ),
    dividerTheme: t.dividerTheme.copyWith(color: c.hairline),
    bottomSheetTheme: t.bottomSheetTheme.copyWith(
      backgroundColor: c.pageBackground,
      surfaceTintColor: Colors.transparent,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(
          top: Radius.circular(CustomerShape.cardRadius),
        ),
      ),
    ),
  );
}

/// The yellow main action (Home's "View cart"): pay / place order.
///
/// [onDark]: the disabled look for the deep-green bar; false on a light page.
ThemeData cartYellowActionTheme(ThemeData base, {bool onDark = true}) {
  final c = base.extension<CustomerColors>() ?? const CustomerColors();
  final s = base.colorScheme;
  return base.copyWith(
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: c.yellow,
        foregroundColor: c.onYellow,
        disabledBackgroundColor: onDark
            ? Colors.white.withValues(alpha: 0.18)
            : s.surfaceContainerHighest,
        disabledForegroundColor: onDark
            ? Colors.white.withValues(alpha: 0.7)
            : s.onSurfaceVariant,
        minimumSize: const Size(64, 52),
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
        ),
        textStyle: const TextStyle(
          fontFamily: customerFontFamily,
          fontSize: 16,
          fontWeight: FontWeight.w800,
        ),
      ),
    ),
    // Progress spinner on the yellow button reads in its ink colour.
    progressIndicatorTheme: base.progressIndicatorTheme.copyWith(
      color: c.onYellow,
    ),
  );
}

/// Home's deep-green bottom bar: the total in white over the yellow action.
/// The blocker line turns a light red so it stays readable on deep green.
class CartDeepActionBar extends StatelessWidget {
  const CartDeepActionBar({required this.child, super.key});

  final Widget child;

  /// Light red for errors on deep green (#FFB4AB, 8.4:1 on #0C3B1F).
  static const onDeepError = Color(0xFFFFB4AB);

  @override
  Widget build(BuildContext context) {
    final base = Theme.of(context);
    final c = context.customerColors;
    final themed = cartYellowActionTheme(base).copyWith(
      colorScheme: base.colorScheme.copyWith(
        error: onDeepError,
        onSurface: Colors.white,
        onSurfaceVariant: c.mintTint,
      ),
      textTheme: base.textTheme.apply(
        bodyColor: Colors.white,
        displayColor: Colors.white,
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: c.yellow,
          minimumSize: const Size(48, CustomerShape.minTap),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: Colors.white,
          minimumSize: const Size(64, 48),
          side: const BorderSide(color: Colors.white70),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
          ),
        ),
      ),
      iconTheme: const IconThemeData(color: Colors.white),
    );
    return Material(
      color: c.deepGreen,
      elevation: 8,
      shadowColor: c.greenShadow,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(
          top: Radius.circular(CustomerShape.cardRadius),
        ),
      ),
      clipBehavior: Clip.antiAlias,
      child: Theme(
        data: themed,
        child: DefaultTextStyle.merge(
          style: const TextStyle(color: Colors.white),
          child: SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(
                CustomerShape.screenPadding,
                JivoSpacing.lg,
                CustomerShape.screenPadding,
                JivoSpacing.lg,
              ),
              child: child,
            ),
          ),
        ),
      ),
    );
  }
}

/// A round tinted well behind a section icon (Home's quick actions).
class CartIconWell extends StatelessWidget {
  const CartIconWell({
    required this.icon,
    this.background,
    this.color,
    this.size = 40,
    super.key,
  });

  final IconData icon;
  final Color? background;
  final Color? color;
  final double size;

  @override
  Widget build(BuildContext context) {
    final c = context.customerColors;
    return ExcludeSemantics(
      child: Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          color: background ?? c.mintTint,
          borderRadius: BorderRadius.circular(size * 0.36),
        ),
        alignment: Alignment.center,
        child: Icon(icon, size: size * 0.55, color: color ?? c.brandGreen),
      ),
    );
  }
}
