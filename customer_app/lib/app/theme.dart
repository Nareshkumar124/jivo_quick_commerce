import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:jivo_core/jivo_core.dart';

/// Customer-only colours that Material's [ColorScheme] does not cover
/// (design `customer-theme-v2.md`). Read with `context.customerColors`.
@immutable
class CustomerColors extends ThemeExtension<CustomerColors> {
  const CustomerColors();

  Color get primaryDeep => const Color(0xFF1F3F1C);
  Color get gold => const Color(0xFFFFC83D);
  Color get onGold => const Color(0xFF3B2600);
  Color get goldLight => const Color(0xFFFFE9A8);
  Color get goldEdge => const Color(0xFF9E6A00);
  Color get imageWell => const Color(0xFFF6EFE3);
  Color get shadow => const Color(0xFF14290F);

  /// `customer.color.warning.tint`: background of non-error attention
  /// notices (price changed, items not supplied), text in onSurface
  /// (15.62:1), icon in `jivoColors.warning`.
  Color get warningTint => const Color(0xFFFFF4D6);

  /// Home redesign (2026-11-21): a pale mint behind the ETA badge, the
  /// home ADD button and the selected tab. Text on it is
  /// `onPrimaryContainer` (#0F2A0D, 13.8:1) or logo green #2D5528 (7.7:1).
  Color get softTint => const Color(0xFFEDF4E9);

  /// Home redesign: the hairline around the home search field and cards
  /// (decorative only, never carries meaning).
  Color get hairline => const Color(0xFFEFE8DC);

  /// Home redesign: the shadow on home cards and the search field, kept
  /// very light (one cheap Material shadow).
  Color get softShadow => const Color(0x2914290F);

  // Home v3 (design "Customer app – Home", 2026-12-02). Home reads these;
  // other screens keep the colours above.

  /// Deep green: the home header, the featured product card, the cart bar.
  Color get deepGreen => const Color(0xFF0C3B1F);

  /// Brand green: main buttons, links, the active state on home.
  Color get brandGreen => const Color(0xFF17642F);

  /// Sunny yellow accents ("20 mins", account button, View cart) with
  /// [onYellow] text on them.
  Color get yellow => const Color(0xFFFFC531);
  Color get onYellow => const Color(0xFF2B2000);

  /// The home page background and white cards on it.
  Color get pageBackground => const Color(0xFFF3F7F1);
  Color get cardSurface => const Color(0xFFFFFFFF);

  /// Home text: main, secondary and muted.
  Color get ink => const Color(0xFF10231A);
  Color get inkSecondary => const Color(0xFF4D5F54);
  Color get inkMuted => const Color(0xFF5B6B60);

  /// Pastel tints behind icons, image wells and cards.
  Color get mintTint => const Color(0xFFDDF3E3);
  Color get aquaTint => const Color(0xFFDFF3F6);
  Color get aquaLight => const Color(0xFFE3F4F6);
  Color get blueTint => const Color(0xFFDCEBFF);
  Color get creamTint => const Color(0xFFFFEDB8);
  Color get peachTint => const Color(0xFFFFE0D6);

  /// Icon colours on the blue, cream and peach tints (quick actions, trust
  /// strip).
  Color get blueInk => const Color(0xFF1D4F91);
  Color get amberInk => const Color(0xFF6B4E00);
  Color get peachInk => const Color(0xFF9A3412);
  Color get boltAmber => const Color(0xFFB7791F);

  /// The "Reorder" button on the aqua "Your usual" card.
  Color get tealButton => const Color(0xFF0B5563);

  /// A soft green-tinted shadow under home cards.
  Color get greenShadow => const Color(0x1F0C3B1F);

  List<Color> get headerGradient => const [
    Color(0xFF1F3F1C),
    Color(0xFF2D5528),
  ];
  List<Color> get offerGradient => const [Color(0xFFFFE9A8), Color(0xFFFFC24D)];

  @override
  CustomerColors copyWith() => this;

  @override
  CustomerColors lerp(ThemeExtension<CustomerColors>? other, double t) => this;
}

/// Home v3 shapes and spacing (design 2026-12-02).
abstract final class CustomerShape {
  /// Cards.
  static const cardRadius = 22.0;

  /// Buttons and fields.
  static const buttonRadius = 14.0;

  /// Left and right page padding on home.
  static const screenPadding = 20.0;

  /// Space between home sections.
  static const sectionGap = 24.0;

  /// The smallest tappable height on home.
  static const minTap = 44.0;
}

/// The app font (SIL OFL 1.1), bundled in `assets/fonts/plus_jakarta_sans`.
const customerFontFamily = 'PlusJakartaSans';

extension CustomerColorsContext on BuildContext {
  CustomerColors get customerColors =>
      Theme.of(this).extension<CustomerColors>() ?? const CustomerColors();
}

/// The customer app theme: Jivo green, gold calls to action on an ivory
/// background. Built on `JivoTheme.light()`, which the rider app keeps.
/// The phone's own bars: a deep-green status bar with white icons (time,
/// battery) and a white navigation bar with dark icons, so both stay visible
/// on the ivory/white theme.
const customerSystemUiStyle = SystemUiOverlayStyle(
  statusBarColor: Color(0xFF1F3F1C),
  statusBarIconBrightness: Brightness.light,
  statusBarBrightness: Brightness.dark,
  systemNavigationBarColor: Color(0xFFFFFFFF),
  systemNavigationBarIconBrightness: Brightness.dark,
  systemNavigationBarDividerColor: Color(0xFFE0E0E0),
);

/// Default for screens without an AppBar (login, OTP, onboarding, splash,
/// location, empty states): they have a light top, so the status icons are
/// dark. Home and AppBar screens set their own light-icon style over the
/// deep-green top. (Android 15 ignores statusBarColor: the app draws behind
/// the bar.)
const customerLightScreenStyle = SystemUiOverlayStyle(
  statusBarColor: Colors.transparent,
  statusBarIconBrightness: Brightness.dark,
  statusBarBrightness: Brightness.light,
  systemNavigationBarColor: Color(0xFFFFFFFF),
  systemNavigationBarIconBrightness: Brightness.dark,
  systemNavigationBarDividerColor: Color(0xFFE0E0E0),
);

/// The customer theme: v2 (green and gold) with the home redesign's light
/// page look on top for every screen (2026-11-21).
ThemeData buildCustomerTheme() =>
    _withFont(lightPageTheme(_buildCustomerThemeV2()));

/// Plus Jakarta Sans everywhere: the text themes, plus the component
/// styles that set their own [TextStyle] (which would otherwise fall back to
/// the platform font).
ThemeData _withFont(ThemeData t) {
  TextStyle? f(TextStyle? s) => s?.copyWith(fontFamily: customerFontFamily);
  WidgetStateProperty<TextStyle?>? fp(WidgetStateProperty<TextStyle?>? p) =>
      p == null
      ? null
      : WidgetStateProperty.resolveWith((s) => f(p.resolve(s)));
  ButtonStyle? b(ButtonStyle? s) => s?.copyWith(textStyle: fp(s.textStyle));
  return t.copyWith(
    textTheme: t.textTheme.apply(fontFamily: customerFontFamily),
    primaryTextTheme: t.primaryTextTheme.apply(fontFamily: customerFontFamily),
    appBarTheme: t.appBarTheme.copyWith(
      titleTextStyle: f(t.appBarTheme.titleTextStyle),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: b(t.filledButtonTheme.style),
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: b(t.elevatedButtonTheme.style),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: b(t.outlinedButtonTheme.style),
    ),
    textButtonTheme: TextButtonThemeData(style: b(t.textButtonTheme.style)),
    navigationBarTheme: t.navigationBarTheme.copyWith(
      labelTextStyle: fp(t.navigationBarTheme.labelTextStyle),
    ),
    chipTheme: t.chipTheme.copyWith(
      labelStyle: f(t.chipTheme.labelStyle),
      secondaryLabelStyle: f(t.chipTheme.secondaryLabelStyle),
    ),
    inputDecorationTheme: t.inputDecorationTheme.copyWith(
      hintStyle: f(t.inputDecorationTheme.hintStyle),
      floatingLabelStyle: f(t.inputDecorationTheme.floatingLabelStyle),
    ),
  );
}

ThemeData _buildCustomerThemeV2() {
  const c = CustomerColors();
  // The green of the official round Jivo logo (2026-11-23).
  const green = Color(0xFF2D5528);
  const ink = Color(0xFF181D17);
  const muted = Color(0xFF424840);
  const outline = Color(0xFF73796F);
  const edge = Color(0xFFE5DCCB);
  const white = Colors.white;
  final base = JivoTheme.light();
  final scheme = ColorScheme.fromSeed(seedColor: green).copyWith(
    primary: green,
    onPrimary: white,
    primaryContainer: const Color(0xFFDCEBD6),
    onPrimaryContainer: const Color(0xFF0F2A0D),
    secondary: c.gold,
    onSecondary: c.onGold,
    secondaryContainer: c.goldLight,
    onSecondaryContainer: c.onGold,
    surface: const Color(0xFFFFF9F0),
    onSurface: ink,
    onSurfaceVariant: muted,
    surfaceContainerLowest: white,
    surfaceContainerLow: white,
    surfaceContainer: white,
    surfaceContainerHigh: const Color(0xFFF6EFE3),
    surfaceContainerHighest: const Color(0xFFECE5D8),
    outline: outline,
    outlineVariant: edge,
    inverseSurface: const Color(0xFF2D322B),
    onInverseSurface: const Color(0xFFEEF2E8),
    error: const Color(0xFFBA1A1A),
    onError: white,
    errorContainer: const Color(0xFFFFDAD6),
    onErrorContainer: const Color(0xFF410002),
    shadow: c.shadow,
    surfaceTint: Colors.transparent,
  );

  TextStyle? t(TextStyle? s, double size, FontWeight w) =>
      s?.copyWith(fontSize: size, fontWeight: w);
  final tt = base.textTheme;
  final text = tt
      .copyWith(
        displaySmall: t(tt.displaySmall, 36, FontWeight.w800),
        headlineMedium: t(tt.headlineMedium, 28, FontWeight.w800),
        headlineSmall: t(tt.headlineSmall, 24, FontWeight.w800),
        titleLarge: t(tt.titleLarge, 22, FontWeight.w800),
        titleMedium: t(tt.titleMedium, 17, FontWeight.w700),
        titleSmall: t(tt.titleSmall, 15, FontWeight.w700),
        bodyLarge: t(tt.bodyLarge, 16, FontWeight.w400),
        bodyMedium: t(tt.bodyMedium, 14, FontWeight.w400),
        bodySmall: t(tt.bodySmall, 12, FontWeight.w400),
        labelLarge: t(tt.labelLarge, 15, FontWeight.w700),
        labelMedium: t(tt.labelMedium, 12, FontWeight.w700),
        labelSmall: t(tt.labelSmall, 11, FontWeight.w600),
      )
      .apply(bodyColor: ink, displayColor: ink);

  final goldButton =
      FilledButton.styleFrom(
        backgroundColor: c.gold,
        foregroundColor: c.onGold,
        minimumSize: const Size(64, 52),
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(JivoRadii.md),
          side: BorderSide(color: c.goldEdge),
        ),
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
      ).copyWith(
        side: WidgetStateProperty.resolveWith(
          (s) => s.contains(WidgetState.disabled)
              ? BorderSide.none
              : BorderSide(color: c.goldEdge),
        ),
        overlayColor: WidgetStateProperty.resolveWith(
          (s) => s.contains(WidgetState.pressed)
              ? c.onGold.withValues(alpha: 0.12)
              : s.contains(WidgetState.hovered)
              ? c.onGold.withValues(alpha: 0.08)
              : null,
        ),
      );

  OutlineInputBorder border(Color color, double width) => OutlineInputBorder(
    borderRadius: BorderRadius.circular(JivoRadii.md),
    borderSide: BorderSide(color: color, width: width),
  );

  return base.copyWith(
    colorScheme: scheme,
    scaffoldBackgroundColor: scheme.surface,
    textTheme: text,
    extensions: [...base.extensions.values, c],
    appBarTheme: AppBarTheme(
      backgroundColor: c.primaryDeep,
      foregroundColor: white,
      systemOverlayStyle: customerSystemUiStyle,
      elevation: 0,
      scrolledUnderElevation: 0,
      surfaceTintColor: Colors.transparent,
      centerTitle: false,
      toolbarHeight: 60,
      titleTextStyle: const TextStyle(
        fontSize: 20,
        fontWeight: FontWeight.w800,
        color: white,
      ),
      iconTheme: const IconThemeData(color: white, size: 24),
      actionsIconTheme: const IconThemeData(color: white, size: 24),
    ),
    cardTheme: CardThemeData(
      color: white,
      surfaceTintColor: Colors.transparent,
      elevation: 1,
      shadowColor: c.shadow,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(JivoRadii.lg),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(style: goldButton),
    elevatedButtonTheme: ElevatedButtonThemeData(style: goldButton),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: green,
        side: const BorderSide(color: green, width: 1.5),
        minimumSize: const Size(64, 48),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(JivoRadii.md),
        ),
        textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: green,
        minimumSize: const Size(48, 48),
        textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
      ),
    ),
    // Home redesign (2026-11-21): a flat white bar under a hairline, line
    // icons, green for the selected tab on a pale-mint pill, neutral grey
    // for the others.
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: white,
      elevation: 0,
      shadowColor: Colors.transparent,
      surfaceTintColor: Colors.transparent,
      height: 64,
      // Home v3: the selected tab sits on a mint pill.
      indicatorColor: c.mintTint,
      indicatorShape: const StadiumBorder(),
      labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
      iconTheme: WidgetStateProperty.resolveWith(
        (s) => IconThemeData(
          size: 24,
          color: s.contains(WidgetState.selected) ? green : muted,
        ),
      ),
      labelTextStyle: WidgetStateProperty.resolveWith(
        (s) => s.contains(WidgetState.selected)
            ? const TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w700,
                color: green,
              )
            : const TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w500,
                color: muted,
              ),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: white,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      enabledBorder: border(outline, 1),
      border: border(outline, 1),
      focusedBorder: border(green, 2),
      errorBorder: border(scheme.error, 1),
      focusedErrorBorder: border(scheme.error, 2),
      hintStyle: const TextStyle(color: muted),
      floatingLabelStyle: const TextStyle(
        color: green,
        fontWeight: FontWeight.w600,
      ),
      prefixIconColor: muted,
    ),
    chipTheme: ChipThemeData(
      backgroundColor: const Color(0xFFF6EFE3),
      selectedColor: c.goldLight,
      side: const BorderSide(color: edge),
      shape: const StadiumBorder(),
      labelStyle: const TextStyle(
        fontSize: 13,
        fontWeight: FontWeight.w600,
        color: ink,
      ),
      secondaryLabelStyle: TextStyle(
        fontSize: 13,
        fontWeight: FontWeight.w700,
        color: c.onGold,
      ),
      checkmarkColor: c.onGold,
      padding: const EdgeInsets.symmetric(horizontal: 12),
      iconTheme: const IconThemeData(size: 18),
    ),
    bottomSheetTheme: const BottomSheetThemeData(
      backgroundColor: white,
      surfaceTintColor: Colors.transparent,
      showDragHandle: true,
      dragHandleColor: outline,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(JivoRadii.xl)),
      ),
    ),
    dividerTheme: const DividerThemeData(color: edge, thickness: 1),
  );
}

/// The home redesign's look for one screen (2026-11-21), applied screen by
/// screen with `Theme(data: lightPageTheme(Theme.of(context)), ...)`: a
/// light app bar on the warm canvas, white cards on a hairline with a soft
/// shadow, green main buttons and pale-mint selected chips. Styles only.
ThemeData lightPageTheme(ThemeData base) {
  final c = base.extension<CustomerColors>() ?? const CustomerColors();
  final s = base.colorScheme;
  final ink = IconThemeData(color: s.onSurface, size: 24);
  final green = FilledButton.styleFrom(
    backgroundColor: s.primary,
    foregroundColor: s.onPrimary,
    disabledBackgroundColor: s.surfaceContainerHighest,
    disabledForegroundColor: s.onSurfaceVariant,
    minimumSize: const Size(64, 52),
    elevation: 0,
    shape: RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(JivoRadii.md),
    ),
    textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
  );
  return base.copyWith(
    // Pale gold surfaces (session-expired card, delivery stage card) turn
    // pale mint; gold "secondary" accents turn green.
    colorScheme: s.copyWith(
      secondary: s.primary,
      onSecondary: s.onPrimary,
      secondaryContainer: c.softTint,
      onSecondaryContainer: s.onPrimaryContainer,
    ),
    appBarTheme: base.appBarTheme.copyWith(
      backgroundColor: s.surface,
      foregroundColor: s.onSurface,
      systemOverlayStyle: customerLightScreenStyle,
      titleTextStyle: base.appBarTheme.titleTextStyle?.copyWith(
        color: s.onSurface,
      ),
      iconTheme: ink,
      actionsIconTheme: ink,
    ),
    cardTheme: base.cardTheme.copyWith(
      elevation: 1,
      shadowColor: c.softShadow,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(JivoRadii.lg),
        side: BorderSide(color: c.hairline),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(style: green),
    elevatedButtonTheme: ElevatedButtonThemeData(style: green),
    chipTheme: base.chipTheme.copyWith(
      backgroundColor: s.surfaceContainerLowest,
      selectedColor: c.softTint,
      side: WidgetStateBorderSide.resolveWith(
        (states) => BorderSide(
          color: states.contains(WidgetState.selected)
              ? s.primary
              : s.outlineVariant,
        ),
      ),
      secondaryLabelStyle: TextStyle(
        fontSize: 13,
        fontWeight: FontWeight.w700,
        color: s.onPrimaryContainer,
      ),
      checkmarkColor: s.primary,
    ),
  );
}
