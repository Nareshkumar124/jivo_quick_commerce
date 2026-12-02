import 'package:flutter/material.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/theme.dart';

/// The Home v3 look (design "Customer app – Home", 2026-12-02) for the
/// entry screens: splash, onboarding, app control, login, OTP, profile and
/// location. Styling only: a mint page, white cards (22), buttons (14) in
/// brand green, pill toggles and white rounded fields.
ThemeData entryTheme(ThemeData base) {
  const c = CustomerColors();
  final radius = BorderRadius.circular(CustomerShape.buttonRadius);
  const font = TextStyle(
    fontFamily: customerFontFamily,
    fontSize: 15,
    fontWeight: FontWeight.w800,
  );
  OutlineInputBorder border(Color color, double width) => OutlineInputBorder(
    borderRadius: radius,
    borderSide: BorderSide(color: color, width: width),
  );
  final input = base.inputDecorationTheme;
  return base.copyWith(
    scaffoldBackgroundColor: c.pageBackground,
    appBarTheme: base.appBarTheme.copyWith(
      backgroundColor: c.pageBackground,
      foregroundColor: c.ink,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
    ),
    progressIndicatorTheme: base.progressIndicatorTheme.copyWith(
      color: c.brandGreen,
      linearTrackColor: c.mintTint,
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: c.brandGreen,
        foregroundColor: Colors.white,
        minimumSize: const Size(64, 52),
        shape: RoundedRectangleBorder(borderRadius: radius),
        textStyle: font,
        elevation: 0,
      ).merge(base.filledButtonTheme.style),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: c.brandGreen,
        backgroundColor: c.cardSurface,
        side: BorderSide(color: c.brandGreen, width: 1.5),
        minimumSize: const Size(64, 52),
        shape: RoundedRectangleBorder(borderRadius: radius),
        textStyle: font,
      ).merge(base.outlinedButtonTheme.style),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: c.brandGreen,
        minimumSize: const Size(48, 48),
        shape: RoundedRectangleBorder(borderRadius: radius),
        textStyle: font.copyWith(fontSize: 14, fontWeight: FontWeight.w700),
      ).merge(base.textButtonTheme.style),
    ),
    segmentedButtonTheme: SegmentedButtonThemeData(
      style: ButtonStyle(
        shape: const WidgetStatePropertyAll(StadiumBorder()),
        minimumSize: const WidgetStatePropertyAll(Size(48, 48)),
        side: WidgetStatePropertyAll(BorderSide(color: c.mintTint, width: 1.5)),
        backgroundColor: WidgetStateProperty.resolveWith(
          (s) => s.contains(WidgetState.selected) ? c.mintTint : c.cardSurface,
        ),
        foregroundColor: WidgetStateProperty.resolveWith(
          (s) =>
              s.contains(WidgetState.selected) ? c.brandGreen : c.inkSecondary,
        ),
        textStyle: WidgetStatePropertyAll(
          font.copyWith(fontSize: 14, fontWeight: FontWeight.w700),
        ),
      ),
    ),
    inputDecorationTheme: input.copyWith(
      filled: true,
      fillColor: c.cardSurface,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
      border: border(input.enabledBorder?.borderSide.color ?? c.inkMuted, 1),
      enabledBorder: border(
        input.enabledBorder?.borderSide.color ?? c.inkMuted,
        1,
      ),
      focusedBorder: border(c.brandGreen, 2),
      errorBorder: border(base.colorScheme.error, 1),
      focusedErrorBorder: border(base.colorScheme.error, 2),
      floatingLabelStyle: (input.floatingLabelStyle ?? const TextStyle())
          .copyWith(color: c.brandGreen),
    ),
    listTileTheme: base.listTileTheme.copyWith(
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
      ),
      minVerticalPadding: 10,
      textColor: c.ink,
      iconColor: c.inkSecondary,
    ),
    dividerTheme: base.dividerTheme.copyWith(color: c.mintTint, space: 1),
  );
}

/// Applies [entryTheme] to [child] (wrap a Scaffold).
class EntryTheme extends StatelessWidget {
  const EntryTheme({required this.child, super.key});

  final Widget child;

  @override
  Widget build(BuildContext context) =>
      Theme(data: entryTheme(Theme.of(context)), child: child);
}

/// A white card, radius 22, with the soft green-tinted shadow.
class EntryCard extends StatelessWidget {
  const EntryCard({
    required this.child,
    this.padding = const EdgeInsets.all(JivoSpacing.lg),
    this.color,
    super.key,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    return Material(
      color: color ?? cc.cardSurface,
      elevation: 6,
      shadowColor: cc.greenShadow,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
      ),
      clipBehavior: Clip.antiAlias,
      child: Padding(padding: padding, child: child),
    );
  }
}

/// A tinted round well behind an icon (decorative: excluded from
/// semantics).
class IconWell extends StatelessWidget {
  const IconWell({
    required this.icon,
    required this.tint,
    required this.iconColor,
    this.size = 44,
    super.key,
  });

  final IconData icon;
  final Color tint;
  final Color iconColor;
  final double size;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Container(
      width: size,
      height: size,
      decoration: BoxDecoration(color: tint, shape: BoxShape.circle),
      child: Icon(icon, size: size * 0.5, color: iconColor),
    ),
  );
}

/// Title text style for entry screens (ink, extra bold).
TextStyle? entryTitleStyle(BuildContext context) => Theme.of(context)
    .textTheme
    .headlineSmall
    ?.copyWith(color: context.customerColors.ink, fontWeight: FontWeight.w800);

/// Secondary body text for entry screens.
TextStyle? entryBodyStyle(BuildContext context) =>
    Theme.of(context).textTheme.bodyMedium
        ?.copyWith(color: context.customerColors.inkSecondary, height: 1.4);
