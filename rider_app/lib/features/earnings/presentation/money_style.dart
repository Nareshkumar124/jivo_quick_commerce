import 'package:flutter/material.dart';

/// Design tokens and small building blocks for the money and records
/// screens (earnings, payouts, cash, history, rating), in the redesigned
/// app's language (deep green headers and hero cards, white cards on a
/// pale green page, yellow for the key amount). Display only: nothing
/// here computes or changes a value.
abstract final class MoneyStyle {
  // Brand.
  static const deepGreen = Color(0xFF0C3B1F);
  static const brandGreen = Color(0xFF17642F);
  static const yellow = Color(0xFFFFC531);
  static const onYellow = Color(0xFF2B2000);

  // Surfaces.
  static const page = Color(0xFFF3F7F1);
  static const card = Color(0xFFFFFFFF);

  // Text.
  static const ink = Color(0xFF10231A);
  static const inkSecondary = Color(0xFF4D5F54);
  static const inkMuted = Color(0xFF5B6B60);
  static const onDeep = Color(0xFFFFFFFF);
  static const onDeepSecondary = Color(0xFFCFE3D5);

  // Tints and their readable inks.
  static const mint = Color(0xFFDDF3E3);
  static const aqua = Color(0xFFDFF3F6);
  static const blue = Color(0xFFDCEBFF);
  static const cream = Color(0xFFFFEDB8);
  static const peach = Color(0xFFFFE0D6);
  static const teal = Color(0xFF0B5563);
  static const blueInk = Color(0xFF1D4F91);
  static const amberInk = Color(0xFF6B4E00);
  static const danger = Color(0xFFB42318);
  static const hairline = Color(0xFFE3EAE4);

  // Shape and spacing.
  static const cardRadius = 22.0;
  static const buttonRadius = 14.0;
  static const pad = 20.0;
  static const sectionGap = 24.0;
  static const itemGap = 12.0;

  static const shadow = [
    BoxShadow(color: Color(0x1F0C3B1F), blurRadius: 18, offset: Offset(0, 6)),
  ];

  /// Deep green app bar with white title and actions.
  static AppBar appBar({required Widget title, List<Widget>? actions}) =>
      AppBar(
        title: title,
        actions: actions,
        backgroundColor: deepGreen,
        foregroundColor: onDeep,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        titleTextStyle: const TextStyle(
          color: onDeep,
          fontSize: 20,
          fontWeight: FontWeight.w700,
        ),
      );

  /// The primary filled button (brand green, 56 dp high, radius 14).
  static ButtonStyle get primaryButton => FilledButton.styleFrom(
    backgroundColor: brandGreen,
    foregroundColor: onDeep,
    minimumSize: const Size(160, 56),
    shape: RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(buttonRadius),
    ),
    textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
  );

  /// The secondary outlined button (brand green outline, 56 dp high).
  static ButtonStyle get secondaryButton => OutlinedButton.styleFrom(
    foregroundColor: brandGreen,
    backgroundColor: card,
    minimumSize: const Size.fromHeight(56),
    side: const BorderSide(color: brandGreen, width: 1.5),
    shape: RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(buttonRadius),
    ),
    textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
  );

  /// A compact text button in brand green with a 48 dp target.
  static ButtonStyle get textButton => TextButton.styleFrom(
    foregroundColor: brandGreen,
    minimumSize: const Size(48, 48),
    shape: RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(buttonRadius),
    ),
    textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
  );
}

/// A rounded card (radius 22, soft green-tinted shadow). With [onTap] the
/// whole card is tappable with an ink ripple.
class MoneyCard extends StatelessWidget {
  const MoneyCard({
    required this.child,
    this.onTap,
    this.color = MoneyStyle.card,
    this.padding = const EdgeInsets.all(MoneyStyle.pad),
    this.margin = const EdgeInsets.only(bottom: MoneyStyle.itemGap),
    super.key,
  });

  final Widget child;
  final VoidCallback? onTap;
  final Color color;
  final EdgeInsetsGeometry padding;
  final EdgeInsetsGeometry margin;

  @override
  Widget build(BuildContext context) {
    final radius = BorderRadius.circular(MoneyStyle.cardRadius);
    final content = Padding(padding: padding, child: child);
    return Padding(
      padding: margin,
      child: DecoratedBox(
        decoration: BoxDecoration(
          color: color,
          borderRadius: radius,
          boxShadow: MoneyStyle.shadow,
        ),
        child: Material(
          type: MaterialType.transparency,
          borderRadius: radius,
          clipBehavior: Clip.antiAlias,
          child: onTap == null
              ? content
              : InkWell(onTap: onTap, child: content),
        ),
      ),
    );
  }
}

/// A fully rounded pill (status chips, counts).
class MoneyPill extends StatelessWidget {
  const MoneyPill({
    required this.child,
    this.color = MoneyStyle.mint,
    this.padding = const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
    super.key,
  });

  final Widget child;
  final Color color;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: ShapeDecoration(color: color, shape: const StadiumBorder()),
    child: Padding(padding: padding, child: child),
  );
}

/// A round tinted icon well (40 dp) for list rows.
class MoneyIconWell extends StatelessWidget {
  const MoneyIconWell({
    required this.icon,
    required this.background,
    required this.foreground,
    super.key,
  });

  final IconData icon;
  final Color background;
  final Color foreground;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Container(
      width: 40,
      height: 40,
      decoration: BoxDecoration(color: background, shape: BoxShape.circle),
      child: Icon(icon, size: 22, color: foreground),
    ),
  );
}

/// A section heading above a group of cards.
class MoneySectionTitle extends StatelessWidget {
  const MoneySectionTitle(this.text, {this.textKey, super.key});

  final String text;
  final Key? textKey;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(
      top: MoneyStyle.sectionGap - MoneyStyle.itemGap,
      bottom: 10,
      left: 4,
      right: 4,
    ),
    child: Semantics(
      header: true,
      child: Text(
        text,
        key: textKey,
        style: Theme.of(context).textTheme.titleMedium
            ?.copyWith(color: MoneyStyle.ink, fontWeight: FontWeight.w800),
      ),
    ),
  );
}
