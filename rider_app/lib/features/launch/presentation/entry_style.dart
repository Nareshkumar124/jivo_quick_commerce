import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// Look of the rider entry screens (launch, login, permissions, onboarding),
/// matching the redesigned customer app (2026-12): deep green headers, brand
/// green buttons, yellow accents, a pale green page with white cards.
///
/// Kept local to these features while `app/theme.dart` is being changed
/// elsewhere; fold into the app theme once that lands.
abstract final class EntryColors {
  /// Headers, hero cards, bottom action bars.
  static const deepGreen = Color(0xFF0C3B1F);

  /// Primary buttons and the active state (7.3:1 with white).
  static const brandGreen = Color(0xFF17642F);

  /// Key accents, with [onYellow] text.
  static const yellow = Color(0xFFFFC531);
  static const onYellow = Color(0xFF2B2000);

  static const page = Color(0xFFF3F7F1);
  static const card = Color(0xFFFFFFFF);

  static const ink = Color(0xFF10231A);
  static const inkSecondary = Color(0xFF4D5F54);
  static const inkMuted = Color(0xFF5B6B60);

  /// Text on [deepGreen] that is not the title (11:1).
  static const onDeepSecondary = Color(0xFFD5E7DA);

  static const mint = Color(0xFFDDF3E3);
  static const aqua = Color(0xFFDFF3F6);
  static const blue = Color(0xFFDCEBFF);
  static const cream = Color(0xFFFFEDB8);
  static const peach = Color(0xFFFFE0D6);
  static const teal = Color(0xFF0B5563);

  /// Field and card outlines (decorative).
  static const outline = Color(0xFFC7D5CB);

  /// Soft green-tinted shadow under cards.
  static const shadow = Color(0x1F0C3B1F);
}

/// Spacing and shape tokens of the entry screens.
abstract final class EntryMetrics {
  static const cardRadius = 22.0;
  static const buttonRadius = 14.0;
  static const padding = 20.0;
  static const sectionGap = 24.0;
  static const primaryHeight = 56.0;
}

/// A white card with the soft green shadow and radius 22.
BoxDecoration entryCardDecoration({Color color = EntryColors.card}) =>
    BoxDecoration(
      color: color,
      borderRadius: BorderRadius.circular(EntryMetrics.cardRadius),
      boxShadow: const [
        BoxShadow(
          color: EntryColors.shadow,
          blurRadius: 18,
          offset: Offset(0, 6),
        ),
      ],
    );

/// The entry theme on top of the app theme: only colours and shapes change,
/// sizes stay at or above the rider minimums (56 dp primary, 48 dp taps).
ThemeData entryThemeData(ThemeData base) {
  final buttonShape = RoundedRectangleBorder(
    borderRadius: BorderRadius.circular(EntryMetrics.buttonRadius),
  );
  const buttonText = TextStyle(fontSize: 18, fontWeight: FontWeight.w700);
  final scheme = base.colorScheme.copyWith(
    primary: EntryColors.brandGreen,
    onPrimary: Colors.white,
    primaryContainer: EntryColors.mint,
    onPrimaryContainer: EntryColors.ink,
    secondaryContainer: EntryColors.mint,
    onSecondaryContainer: EntryColors.ink,
    surface: EntryColors.card,
    onSurface: EntryColors.ink,
    onSurfaceVariant: EntryColors.inkSecondary,
    outline: EntryColors.outline,
  );
  OutlineInputBorder field(Color color, double width) => OutlineInputBorder(
    borderRadius: BorderRadius.circular(EntryMetrics.buttonRadius),
    borderSide: BorderSide(color: color, width: width),
  );

  return base.copyWith(
    colorScheme: scheme,
    scaffoldBackgroundColor: EntryColors.page,
    appBarTheme: base.appBarTheme.copyWith(
      backgroundColor: EntryColors.deepGreen,
      foregroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      iconTheme: const IconThemeData(color: Colors.white),
      actionsIconTheme: const IconThemeData(color: Colors.white),
      titleTextStyle: const TextStyle(
        color: Colors.white,
        fontSize: 20,
        fontWeight: FontWeight.w700,
      ),
      systemOverlayStyle: SystemUiOverlayStyle.light,
    ),
    textTheme: base.textTheme.apply(
      bodyColor: EntryColors.ink,
      displayColor: EntryColors.ink,
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: EntryColors.brandGreen,
        foregroundColor: Colors.white,
        minimumSize: const Size(64, EntryMetrics.primaryHeight),
        shape: buttonShape,
        textStyle: buttonText,
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: EntryColors.brandGreen,
        backgroundColor: EntryColors.card,
        minimumSize: const Size(64, 52),
        shape: buttonShape,
        side: const BorderSide(color: EntryColors.brandGreen, width: 2),
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: EntryColors.brandGreen,
        minimumSize: const Size(48, 48),
        shape: buttonShape,
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
      ),
    ),
    segmentedButtonTheme: SegmentedButtonThemeData(
      style: ButtonStyle(
        backgroundColor: WidgetStateProperty.resolveWith(
          (states) => states.contains(WidgetState.selected)
              ? EntryColors.deepGreen
              : EntryColors.card,
        ),
        foregroundColor: WidgetStateProperty.resolveWith(
          (states) => states.contains(WidgetState.selected)
              ? Colors.white
              : EntryColors.ink,
        ),
        side: const WidgetStatePropertyAll(
          BorderSide(color: EntryColors.deepGreen, width: 1.5),
        ),
        textStyle: const WidgetStatePropertyAll(
          TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
        ),
      ),
    ),
    inputDecorationTheme: base.inputDecorationTheme.copyWith(
      filled: true,
      fillColor: EntryColors.card,
      border: field(EntryColors.outline, 1.5),
      enabledBorder: field(EntryColors.outline, 1.5),
      focusedBorder: field(EntryColors.brandGreen, 2.5),
      errorBorder: field(scheme.error, 2),
      focusedErrorBorder: field(scheme.error, 2.5),
      floatingLabelStyle: const TextStyle(
        color: EntryColors.brandGreen,
        fontWeight: FontWeight.w600,
      ),
      labelStyle: const TextStyle(color: EntryColors.inkSecondary),
      hintStyle: const TextStyle(color: EntryColors.inkMuted),
    ),
    cardTheme: base.cardTheme.copyWith(
      color: EntryColors.card,
      surfaceTintColor: Colors.transparent,
      elevation: 3,
      shadowColor: EntryColors.shadow,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(EntryMetrics.cardRadius),
      ),
    ),
    progressIndicatorTheme: base.progressIndicatorTheme.copyWith(
      color: EntryColors.brandGreen,
    ),
    dividerTheme: base.dividerTheme.copyWith(color: EntryColors.outline),
    snackBarTheme: base.snackBarTheme.copyWith(
      backgroundColor: EntryColors.deepGreen,
      contentTextStyle: const TextStyle(color: Colors.white, fontSize: 16),
      actionTextColor: EntryColors.yellow,
    ),
  );
}

/// Applies [entryThemeData] to [child] (wrap each entry screen's Scaffold).
class EntryTheme extends StatelessWidget {
  const EntryTheme({required this.child, super.key});

  final Widget child;

  @override
  Widget build(BuildContext context) =>
      Theme(data: entryThemeData(Theme.of(context)), child: child);
}

/// A round pastel badge holding an icon (hero and message screens).
class EntryIconBadge extends StatelessWidget {
  const EntryIconBadge({
    required this.icon,
    this.size = 96,
    this.background = EntryColors.mint,
    this.foreground = EntryColors.brandGreen,
    super.key,
  });

  final IconData icon;
  final double size;
  final Color background;
  final Color foreground;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Container(
      width: size,
      height: size,
      decoration: BoxDecoration(color: background, shape: BoxShape.circle),
      child: Icon(icon, size: size * 0.5, color: foreground),
    ),
  );
}

/// The deep green hero block at the top of an entry screen: optional
/// leading (logo or badge), a bold white title and a softer subtitle.
/// Rounded at the bottom; scrolls with the page content.
class EntryHero extends StatelessWidget {
  const EntryHero({
    required this.title,
    this.subtitle,
    this.leading,
    this.titleKey,
    this.subtitleKey,
    this.safeTop = false,
    this.padding = const EdgeInsets.fromLTRB(
      EntryMetrics.padding,
      EntryMetrics.padding,
      EntryMetrics.padding,
      EntryMetrics.sectionGap,
    ),
    super.key,
  });

  final String title;
  final String? subtitle;
  final Widget? leading;
  final Key? titleKey;
  final Key? subtitleKey;

  /// Extends the green under the status bar (screens without an app bar).
  final bool safeTop;
  final EdgeInsets padding;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return DecoratedBox(
      position: DecorationPosition.background,
      decoration: const BoxDecoration(
        color: EntryColors.deepGreen,
        borderRadius: BorderRadius.vertical(
          bottom: Radius.circular(EntryMetrics.cardRadius + 6),
        ),
      ),
      child: Padding(
        padding: safeTop
            ? padding.copyWith(
                top: padding.top + MediaQuery.paddingOf(context).top,
              )
            : padding,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            if (leading != null) ...[leading!, const SizedBox(height: 16)],
            Text(
              title,
              key: titleKey,
              style: text.headlineSmall?.copyWith(
                color: Colors.white,
                fontWeight: FontWeight.w700,
              ),
            ),
            if (subtitle != null) ...[
              const SizedBox(height: 8),
              Text(
                subtitle!,
                key: subtitleKey,
                style: text.bodyLarge?.copyWith(
                  color: EntryColors.onDeepSecondary,
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

/// A white rounded card with padding 20 (lists, forms, notices).
class EntryCard extends StatelessWidget {
  const EntryCard({
    required this.child,
    this.color = EntryColors.card,
    this.padding = const EdgeInsets.all(EntryMetrics.padding),
    this.margin = EdgeInsets.zero,
    super.key,
  });

  final Widget child;
  final Color color;
  final EdgeInsets padding;
  final EdgeInsets margin;

  @override
  Widget build(BuildContext context) {
    final radius = BorderRadius.circular(EntryMetrics.cardRadius);
    // The shadow is drawn behind a Material, so list tiles and ink inside
    // the card keep their splashes.
    return Padding(
      padding: margin,
      child: DecoratedBox(
        decoration: BoxDecoration(
          borderRadius: radius,
          boxShadow: entryCardDecoration().boxShadow,
        ),
        child: Material(
          color: color,
          borderRadius: radius,
          clipBehavior: Clip.antiAlias,
          child: Padding(padding: padding, child: child),
        ),
      ),
    );
  }
}

/// A pinned bottom area for the primary action: white, rounded at the top,
/// with the soft shadow, so the main button stands out outdoors.
class EntryActionBar extends StatelessWidget {
  const EntryActionBar({required this.child, super.key});

  final Widget child;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: const BoxDecoration(
      color: EntryColors.card,
      borderRadius: BorderRadius.vertical(
        top: Radius.circular(EntryMetrics.cardRadius),
      ),
      boxShadow: [
        BoxShadow(
          color: EntryColors.shadow,
          blurRadius: 18,
          offset: Offset(0, -4),
        ),
      ],
    ),
    child: Padding(
      padding: const EdgeInsets.fromLTRB(
        EntryMetrics.padding,
        16,
        EntryMetrics.padding,
        16,
      ),
      child: child,
    ),
  );
}

/// "Step 1 of 3" as a fully rounded yellow pill.
class EntryStepPill extends StatelessWidget {
  const EntryStepPill(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => Align(
    alignment: AlignmentDirectional.centerStart,
    child: DecoratedBox(
      decoration: BoxDecoration(
        color: EntryColors.yellow,
        borderRadius: BorderRadius.circular(999),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
        child: Text(
          text,
          style: const TextStyle(
            color: EntryColors.onYellow,
            fontSize: 14,
            fontWeight: FontWeight.w800,
          ),
        ),
      ),
    ),
  );
}

/// A bold section heading with a short brand green bar before it.
class EntrySectionTitle extends StatelessWidget {
  const EntrySectionTitle(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => Row(
    children: [
      Container(
        width: 4,
        height: 22,
        decoration: BoxDecoration(
          color: EntryColors.brandGreen,
          borderRadius: BorderRadius.circular(2),
        ),
      ),
      const SizedBox(width: 10),
      Expanded(
        child: Text(
          text,
          style: Theme.of(context).textTheme.titleLarge
              ?.copyWith(color: EntryColors.ink, fontWeight: FontWeight.w800),
        ),
      ),
    ],
  );
}
