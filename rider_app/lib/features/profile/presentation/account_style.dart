import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// The redesigned look (same design language as the customer app's Home
/// v3, 2026-12-02) for the rider's account area: profile, delete account,
/// help, tickets, inbox, legal pages and the location debug screen.
///
/// Styles only; no behaviour lives here. The tokens are local consts while
/// the app theme is being reworked elsewhere; they can move into
/// `app/theme.dart` later.
abstract final class AccountColors {
  /// Profile header and its app bar.
  static const deepGreen = Color(0xFF0C3B1F);

  /// Primary buttons, active states.
  static const brandGreen = Color(0xFF17642F);

  /// Accents and the avatar.
  static const yellow = Color(0xFFFFC531);
  static const onYellow = Color(0xFF2B2000);

  static const page = Color(0xFFF3F7F1);
  static const card = Color(0xFFFFFFFF);

  static const ink = Color(0xFF10231A);
  static const inkSecondary = Color(0xFF4D5F54);
  static const inkMuted = Color(0xFF5B6B60);

  static const mint = Color(0xFFDDF3E3);
  static const aqua = Color(0xFFDFF3F6);
  static const blue = Color(0xFFDCEBFF);
  static const cream = Color(0xFFFFEDB8);
  static const peach = Color(0xFFFFE0D6);
  static const teal = Color(0xFF0B5563);

  /// Icon colours on the tints (all 7:1 or more on their tint).
  static const blueInk = Color(0xFF15457F);
  static const amberInk = Color(0xFF5C3B00);
  static const peachInk = Color(0xFF7A2A12);

  static const danger = Color(0xFFBA1A1A);
  static const dangerTint = Color(0xFFFFE3E0);

  /// Soft green-tinted card shadow.
  static const shadow = Color(0x3317642F);
}

abstract final class AccountShape {
  static const double cardRadius = 22;
  static const double buttonRadius = 14;
  static const double padding = 20;
  static const double sectionGap = 24;

  /// Rider primary actions stay at least 56 dp tall.
  static const double primaryHeight = 56;
  static const double rowMinHeight = 64;
}

/// Status and navigation bar icons on the deep-green header.
const SystemUiOverlayStyle accountOnDeepUiStyle = SystemUiOverlayStyle(
  statusBarColor: Colors.transparent,
  statusBarIconBrightness: Brightness.light,
  statusBarBrightness: Brightness.dark,
);

/// Wrap a screen's [Scaffold] to get the mint-white page, a light app bar,
/// white 22-radius cards with a soft green shadow, brand-green 14-radius
/// buttons and fields, and pill chips.
class AccountPageTheme extends StatelessWidget {
  const AccountPageTheme({required this.child, super.key});

  final Widget child;

  @override
  Widget build(BuildContext context) =>
      Theme(data: accountPageTheme(Theme.of(context)), child: child);
}

/// The theme [AccountPageTheme] applies, built on the rider theme (its
/// text sizes and 56 dp buttons are kept).
ThemeData accountPageTheme(ThemeData base) {
  final s = base.colorScheme;
  final buttonShape = RoundedRectangleBorder(
    borderRadius: BorderRadius.circular(AccountShape.buttonRadius),
  );
  const buttonText = TextStyle(fontSize: 18, fontWeight: FontWeight.w800);
  final filled = FilledButton.styleFrom(
    backgroundColor: AccountColors.brandGreen,
    foregroundColor: Colors.white,
    disabledBackgroundColor: s.surfaceContainerHighest,
    disabledForegroundColor: s.onSurfaceVariant,
    minimumSize: const Size(64, AccountShape.primaryHeight),
    elevation: 0,
    shape: buttonShape,
    textStyle: buttonText,
  );
  OutlineInputBorder border(Color color, double width) => OutlineInputBorder(
    borderRadius: BorderRadius.circular(AccountShape.buttonRadius),
    borderSide: BorderSide(color: color, width: width),
  );
  const ink = IconThemeData(color: AccountColors.ink, size: 24);
  return base.copyWith(
    scaffoldBackgroundColor: AccountColors.page,
    colorScheme: s.copyWith(
      primary: AccountColors.brandGreen,
      onPrimary: Colors.white,
      primaryContainer: AccountColors.mint,
      onPrimaryContainer: AccountColors.ink,
      onSurface: AccountColors.ink,
      onSurfaceVariant: AccountColors.inkSecondary,
      outlineVariant: AccountColors.mint,
      secondaryContainer: AccountColors.mint,
      onSecondaryContainer: AccountColors.ink,
    ),
    textTheme: base.textTheme.apply(
      bodyColor: AccountColors.ink,
      displayColor: AccountColors.ink,
    ),
    appBarTheme: base.appBarTheme.copyWith(
      backgroundColor: AccountColors.page,
      foregroundColor: AccountColors.ink,
      surfaceTintColor: Colors.transparent,
      scrolledUnderElevation: 0,
      titleTextStyle:
          (base.appBarTheme.titleTextStyle ?? base.textTheme.titleLarge)
              ?.copyWith(color: AccountColors.ink, fontWeight: FontWeight.w800),
      iconTheme: ink,
      actionsIconTheme: ink,
    ),
    cardTheme: base.cardTheme.copyWith(
      color: AccountColors.card,
      elevation: 2,
      shadowColor: AccountColors.shadow,
      surfaceTintColor: Colors.transparent,
      margin: const EdgeInsets.symmetric(vertical: 6),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AccountShape.cardRadius),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(style: filled),
    elevatedButtonTheme: ElevatedButtonThemeData(style: filled),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: AccountColors.brandGreen,
        backgroundColor: AccountColors.card,
        side: const BorderSide(color: AccountColors.brandGreen, width: 2),
        minimumSize: const Size(64, 48),
        shape: buttonShape,
        textStyle: buttonText.copyWith(fontWeight: FontWeight.w700),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: AccountColors.brandGreen,
        minimumSize: const Size(48, 48),
        shape: buttonShape,
        textStyle: buttonText.copyWith(
          fontSize: 16,
          fontWeight: FontWeight.w700,
        ),
      ),
    ),
    iconButtonTheme: IconButtonThemeData(
      style: IconButton.styleFrom(minimumSize: const Size(48, 48)),
    ),
    inputDecorationTheme: base.inputDecorationTheme.copyWith(
      filled: true,
      fillColor: AccountColors.card,
      border: border(AccountColors.mint, 1.5),
      enabledBorder: border(AccountColors.mint, 1.5),
      focusedBorder: border(AccountColors.brandGreen, 2),
      errorBorder: border(s.error, 1.5),
      focusedErrorBorder: border(s.error, 2),
      floatingLabelStyle: const TextStyle(color: AccountColors.brandGreen),
    ),
    chipTheme: base.chipTheme.copyWith(
      backgroundColor: AccountColors.card,
      selectedColor: AccountColors.mint,
      shape: const StadiumBorder(),
      labelStyle: const TextStyle(
        color: AccountColors.ink,
        fontWeight: FontWeight.w700,
      ),
      side: WidgetStateBorderSide.resolveWith(
        (states) => BorderSide(
          color: states.contains(WidgetState.selected)
              ? AccountColors.brandGreen
              : AccountColors.mint,
          width: 1.5,
        ),
      ),
      checkmarkColor: AccountColors.brandGreen,
    ),
    floatingActionButtonTheme: base.floatingActionButtonTheme.copyWith(
      backgroundColor: AccountColors.brandGreen,
      foregroundColor: Colors.white,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AccountShape.buttonRadius),
      ),
    ),
    dividerTheme: base.dividerTheme.copyWith(color: AccountColors.mint),
    listTileTheme: base.listTileTheme.copyWith(
      iconColor: AccountColors.brandGreen,
      textColor: AccountColors.ink,
    ),
    expansionTileTheme: base.expansionTileTheme.copyWith(
      iconColor: AccountColors.brandGreen,
      collapsedIconColor: AccountColors.inkSecondary,
      textColor: AccountColors.ink,
      collapsedTextColor: AccountColors.ink,
      shape: const Border(),
      collapsedShape: const Border(),
    ),
    progressIndicatorTheme: base.progressIndicatorTheme.copyWith(
      color: AccountColors.brandGreen,
    ),
    snackBarTheme: base.snackBarTheme.copyWith(
      backgroundColor: AccountColors.ink,
      behavior: SnackBarBehavior.floating,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AccountShape.buttonRadius),
      ),
    ),
    dialogTheme: base.dialogTheme.copyWith(
      backgroundColor: AccountColors.card,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(AccountShape.cardRadius),
      ),
    ),
  );
}

/// A tint and the icon colour on it.
typedef AccountTint = ({Color tint, Color ink});

/// The five tints in a fixed order, for rows of icon wells.
const List<AccountTint> accountTints = [
  (tint: AccountColors.mint, ink: AccountColors.brandGreen),
  (tint: AccountColors.blue, ink: AccountColors.blueInk),
  (tint: AccountColors.cream, ink: AccountColors.amberInk),
  (tint: AccountColors.peach, ink: AccountColors.peachInk),
  (tint: AccountColors.aqua, ink: AccountColors.teal),
];

const AccountTint accountDangerTint = (
  tint: AccountColors.dangerTint,
  ink: AccountColors.danger,
);

/// A rounded square with a tinted fill behind an icon (decorative).
class IconWell extends StatelessWidget {
  const IconWell({
    required this.icon,
    required this.tint,
    this.size = 44,
    super.key,
  });

  final IconData icon;
  final AccountTint tint;
  final double size;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: tint.tint,
        borderRadius: BorderRadius.circular(size * 0.32),
      ),
      child: Icon(icon, color: tint.ink, size: size * 0.54),
    ),
  );
}

/// A white card (radius 22) with the soft green shadow; tappable when
/// [onTap] is set.
class AccountCard extends StatelessWidget {
  const AccountCard({
    required this.child,
    this.onTap,
    this.padding = const EdgeInsets.all(16),
    this.color,
    super.key,
  });

  final Widget child;
  final VoidCallback? onTap;
  final EdgeInsetsGeometry padding;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final radius = BorderRadius.circular(AccountShape.cardRadius);
    return Material(
      color: color ?? AccountColors.card,
      elevation: 2,
      shadowColor: AccountColors.shadow,
      borderRadius: radius,
      clipBehavior: Clip.antiAlias,
      child: onTap == null
          ? Padding(padding: padding, child: child)
          : InkWell(
              onTap: onTap,
              child: Padding(padding: padding, child: child),
            ),
    );
  }
}

/// Rows in one white card, split by pale hairlines.
class AccountGroup extends StatelessWidget {
  const AccountGroup({required this.children, super.key});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) => AccountCard(
    padding: const EdgeInsets.symmetric(vertical: 6),
    child: Column(
      children: [
        for (var i = 0; i < children.length; i++) ...[
          if (i > 0)
            const Divider(
              height: 1,
              indent: 76,
              endIndent: 16,
              color: AccountColors.page,
            ),
          children[i],
        ],
      ],
    ),
  );
}

/// A tappable list row with a tinted icon well (at least 64 dp tall).
class AccountRow extends StatelessWidget {
  const AccountRow({
    required this.icon,
    required this.tint,
    required this.title,
    this.subtitle,
    this.subtitleKey,
    this.subtitleStyle,
    this.onTap,
    this.trailing = const Icon(
      Icons.chevron_right,
      color: AccountColors.inkSecondary,
    ),
    this.titleColor,
    this.enabled = true,
    super.key,
  });

  final IconData icon;
  final AccountTint tint;
  final String title;
  final String? subtitle;
  final Key? subtitleKey;
  final TextStyle? subtitleStyle;
  final VoidCallback? onTap;
  final Widget? trailing;
  final Color? titleColor;
  final bool enabled;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return ListTile(
      minTileHeight: AccountShape.rowMinHeight,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16),
      enabled: enabled,
      leading: IconWell(icon: icon, tint: tint),
      title: Text(
        title,
        style: text.titleMedium?.copyWith(
          color: titleColor ?? AccountColors.ink,
          fontWeight: FontWeight.w700,
        ),
      ),
      subtitle: subtitle == null
          ? null
          : Text(
              subtitle!,
              key: subtitleKey,
              style:
                  subtitleStyle ??
                  text.bodyMedium?.copyWith(color: AccountColors.inkSecondary),
            ),
      trailing: trailing,
      onTap: onTap,
    );
  }
}

/// A section title on the page background.
class AccountSectionTitle extends StatelessWidget {
  const AccountSectionTitle(this.text, {this.top = true, super.key});

  final String text;

  /// Adds the 24 dp section gap above the title.
  final bool top;

  @override
  Widget build(BuildContext context) => Padding(
    padding: EdgeInsets.only(
      top: top ? AccountShape.sectionGap : 0,
      bottom: 12,
      left: 4,
    ),
    child: Semantics(
      header: true,
      child: Text(
        text,
        style: Theme.of(context).textTheme.titleLarge
            ?.copyWith(color: AccountColors.ink, fontWeight: FontWeight.w800),
      ),
    ),
  );
}

/// A fully rounded status pill.
class AccountPill extends StatelessWidget {
  const AccountPill({
    required this.label,
    required this.tint,
    this.icon,
    super.key,
  });

  final String label;
  final AccountTint tint;
  final IconData? icon;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
    decoration: ShapeDecoration(color: tint.tint, shape: const StadiumBorder()),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (icon != null) ...[
          ExcludeSemantics(child: Icon(icon, size: 16, color: tint.ink)),
          const SizedBox(width: 4),
        ],
        Flexible(
          child: Text(
            label,
            style: TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.w800,
              color: tint.ink,
            ),
          ),
        ),
      ],
    ),
  );
}
