import 'package:flutter/material.dart';

import '../../../app/theme.dart';

/// Home v3 look (design "Customer app – Home", 2026-12-02) for the account
/// area: Account, profile, addresses, rewards, referral, inbox, help,
/// tickets and CMS pages. Styles only; no behaviour lives here.
///
/// Wrap a screen's [Scaffold] in [AccountPageTheme] to get the mint-white
/// page, a light app bar, white 22-radius cards with a soft green shadow,
/// brand-green 14-radius buttons and fields, and pill chips.
class AccountPageTheme extends StatelessWidget {
  const AccountPageTheme({required this.child, super.key});

  final Widget child;

  @override
  Widget build(BuildContext context) =>
      Theme(data: accountPageTheme(Theme.of(context)), child: child);
}

/// The theme [AccountPageTheme] applies, built on the app theme.
ThemeData accountPageTheme(ThemeData base) {
  final cc = base.extension<CustomerColors>() ?? const CustomerColors();
  final s = base.colorScheme;
  const font = customerFontFamily;
  final buttonShape = RoundedRectangleBorder(
    borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
  );
  const buttonText = TextStyle(
    fontFamily: font,
    fontSize: 16,
    fontWeight: FontWeight.w800,
  );
  final filled = FilledButton.styleFrom(
    backgroundColor: cc.brandGreen,
    foregroundColor: Colors.white,
    disabledBackgroundColor: s.surfaceContainerHighest,
    disabledForegroundColor: s.onSurfaceVariant,
    minimumSize: const Size(64, 52),
    elevation: 0,
    shape: buttonShape,
    textStyle: buttonText,
  );
  OutlineInputBorder border(Color color, double width) => OutlineInputBorder(
    borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
    borderSide: BorderSide(color: color, width: width),
  );
  final ink = IconThemeData(color: cc.ink, size: 24);
  return base.copyWith(
    scaffoldBackgroundColor: cc.pageBackground,
    colorScheme: s.copyWith(
      primary: cc.brandGreen,
      onSurface: cc.ink,
      onSurfaceVariant: cc.inkSecondary,
      outlineVariant: cc.mintTint,
      secondaryContainer: cc.mintTint,
    ),
    textTheme: base.textTheme.apply(bodyColor: cc.ink, displayColor: cc.ink),
    appBarTheme: base.appBarTheme.copyWith(
      backgroundColor: cc.pageBackground,
      foregroundColor: cc.ink,
      titleTextStyle: base.appBarTheme.titleTextStyle?.copyWith(color: cc.ink),
      iconTheme: ink,
      actionsIconTheme: ink,
    ),
    cardTheme: base.cardTheme.copyWith(
      color: cc.cardSurface,
      elevation: 2,
      shadowColor: cc.greenShadow,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(style: filled),
    elevatedButtonTheme: ElevatedButtonThemeData(style: filled),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: cc.brandGreen,
        side: BorderSide(color: cc.brandGreen, width: 1.5),
        minimumSize: const Size(64, 48),
        shape: buttonShape,
        textStyle: buttonText.copyWith(
          fontSize: 15,
          fontWeight: FontWeight.w700,
        ),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: cc.brandGreen,
        minimumSize: const Size(48, 48),
        shape: buttonShape,
        textStyle: buttonText.copyWith(
          fontSize: 15,
          fontWeight: FontWeight.w700,
        ),
      ),
    ),
    inputDecorationTheme: base.inputDecorationTheme.copyWith(
      fillColor: cc.cardSurface,
      border: border(cc.mintTint, 1.5),
      enabledBorder: border(cc.mintTint, 1.5),
      focusedBorder: border(cc.brandGreen, 2),
      errorBorder: border(s.error, 1),
      focusedErrorBorder: border(s.error, 2),
      floatingLabelStyle: base.inputDecorationTheme.floatingLabelStyle
          ?.copyWith(color: cc.brandGreen),
    ),
    chipTheme: base.chipTheme.copyWith(
      backgroundColor: cc.cardSurface,
      selectedColor: cc.mintTint,
      shape: const StadiumBorder(),
      side: WidgetStateBorderSide.resolveWith(
        (states) => BorderSide(
          color: states.contains(WidgetState.selected)
              ? cc.brandGreen
              : cc.mintTint,
        ),
      ),
      checkmarkColor: cc.brandGreen,
    ),
    floatingActionButtonTheme: base.floatingActionButtonTheme.copyWith(
      backgroundColor: cc.brandGreen,
      foregroundColor: Colors.white,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(CustomerShape.buttonRadius),
      ),
      extendedTextStyle: buttonText.copyWith(fontSize: 15),
    ),
    dividerTheme: base.dividerTheme.copyWith(color: cc.mintTint),
    listTileTheme: base.listTileTheme.copyWith(
      iconColor: cc.brandGreen,
      textColor: cc.ink,
    ),
  );
}

/// A tint and the icon colour on it (Home's quick actions).
typedef AccountTint = ({Color tint, Color ink});

/// The five Home tints in a fixed order, for rows of icon wells.
List<AccountTint> accountTints(CustomerColors cc) => [
  (tint: cc.mintTint, ink: cc.brandGreen),
  (tint: cc.blueTint, ink: cc.blueInk),
  (tint: cc.creamTint, ink: cc.amberInk),
  (tint: cc.peachTint, ink: cc.peachInk),
  (tint: cc.aquaTint, ink: cc.tealButton),
];

/// A rounded square with a tinted fill behind an icon (decorative).
class IconWell extends StatelessWidget {
  const IconWell({
    required this.icon,
    required this.tint,
    required this.color,
    this.size = 40,
    super.key,
  });

  final IconData icon;
  final Color tint;
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: tint,
        borderRadius: BorderRadius.circular(size * 0.32),
      ),
      child: Icon(icon, color: color, size: size * 0.52),
    ),
  );
}

/// A white card (radius 22) with Home's soft green shadow; tappable when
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
    final cc = context.customerColors;
    final radius = BorderRadius.circular(CustomerShape.cardRadius);
    return Material(
      color: color ?? cc.cardSurface,
      elevation: 2,
      shadowColor: cc.greenShadow,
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

/// Rows in one white card, split by pale hairlines, with page padding
/// around it (Account's grouped lists).
class AccountGroup extends StatelessWidget {
  const AccountGroup({
    required this.children,
    this.margin = const EdgeInsets.symmetric(
      horizontal: CustomerShape.screenPadding,
    ),
    super.key,
  });

  final List<Widget> children;
  final EdgeInsetsGeometry margin;

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    return Padding(
      padding: margin,
      child: AccountCard(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Column(
          children: [
            for (var i = 0; i < children.length; i++) ...[
              if (i > 0)
                Divider(
                  height: 1,
                  indent: 72,
                  endIndent: 16,
                  color: cc.pageBackground,
                ),
              children[i],
            ],
          ],
        ),
      ),
    );
  }
}

/// A section title on the page background (Home's section headers).
class AccountSectionTitle extends StatelessWidget {
  const AccountSectionTitle(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(
      CustomerShape.screenPadding,
      CustomerShape.sectionGap,
      CustomerShape.screenPadding,
      12,
    ),
    child: Semantics(
      header: true,
      child: Text(
        text,
        style: Theme.of(context).textTheme.titleMedium?.copyWith(
          color: context.customerColors.ink,
          fontWeight: FontWeight.w800,
        ),
      ),
    ),
  );
}
