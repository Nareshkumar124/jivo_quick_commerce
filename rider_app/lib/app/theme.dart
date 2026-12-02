import 'package:flutter/material.dart';
import 'package:jivo_core/jivo_core.dart';

/// Rider sizes from `design/tokens/rider.tokens.json` (`rider.size.*`, dp).
/// Minimum height of rider primary actions (agent rule 9: at least 56 dp).
const double kRiderPrimaryActionHeight = 56;

/// `rider.size.onlineControl`: home's bottom-pinned online control.
const double kRiderOnlineControlHeight = 72;

/// `rider.size.offerAccept`.
const double kRiderAcceptHeight = 64;

/// `rider.size.listRowMin`: permissions gate rows, home records rows.
const double kRiderListRowMin = 64;

/// Rider high-contrast (sunlight) colours, built from
/// `design/tokens/rider.tokens.json` (UX audit RD-05). Every text pair is
/// 7:1 or more except [danger], which is always paired with an icon and
/// words. Online/success green ([onlineBg]) and COD amber keep their
/// meaning. Since the redesign (2026-12-02) the theme's primary is
/// [brandGreen] #17642F; the logo green stays for the launcher and splash.
///
/// Read with `RiderColors.of(context)`.
@immutable
class RiderColors extends ThemeExtension<RiderColors> {
  const RiderColors({
    required this.surface,
    required this.textPrimary,
    required this.textSecondary,
    required this.onlineBg,
    required this.onlineFg,
    required this.codBg,
    required this.codBorder,
    required this.codText,
    required this.danger,
    required this.onDanger,
    required this.neutralContainer,
  });

  /// The values of `rider.tokens.json`.
  static const light = RiderColors(
    surface: Color(0xFFFFFFFF),
    textPrimary: Color(0xFF10231A),
    textSecondary: Color(0xFF4D5F54),
    onlineBg: Color(0xFF17642F),
    onlineFg: Color(0xFFFFFFFF),
    codBg: Color(0xFFFFF4D6),
    codBorder: Color(0xFF8A5300),
    codText: Color(0xFF10231A),
    danger: Color(0xFFBA1A1A),
    onDanger: Color(0xFFFFFFFF),
    neutralContainer: Color(0xFFEAF1E7),
  );

  /// `rider.border.*` width.
  static const borderWidth = 2.0;

  static RiderColors of(BuildContext context) =>
      Theme.of(context).extension<RiderColors>() ?? light;

  final Color surface;
  final Color textPrimary;
  final Color textSecondary;
  final Color onlineBg;
  final Color onlineFg;
  final Color codBg;
  final Color codBorder;
  final Color codText;
  final Color danger;
  final Color onDanger;
  final Color neutralContainer;

  // Redesign tokens (2026-12-02, same language as customer_app home v3).
  // Constants, so they need no copyWith/lerp.

  /// Headers, hero cards, bottom action bars. White text on it (13.9:1).
  Color get deepGreen => const Color(0xFF0C3B1F);

  /// Primary buttons, active state. White text on it (7.0:1).
  Color get brandGreen => const Color(0xFF17642F);

  /// Key call to action / accent, always with [onYellow] text (11.7:1).
  Color get yellow => const Color(0xFFFFC531);
  Color get onYellow => const Color(0xFF2B2000);

  /// Page background and the white cards on it.
  Color get page => const Color(0xFFF3F7F1);
  Color get card => const Color(0xFFFFFFFF);

  /// Muted text (secondary is [textSecondary]).
  Color get textMuted => const Color(0xFF5B6B60);

  /// Pastel tints for icon wells and soft cards.
  Color get mint => const Color(0xFFDDF3E3);
  Color get aqua => const Color(0xFFDFF3F6);
  Color get blue => const Color(0xFFDCEBFF);
  Color get cream => const Color(0xFFFFEDB8);
  Color get peach => const Color(0xFFFFE0D6);

  /// Icon colours on the tints above (all 4.5:1 or more on their tint).
  Color get mintInk => const Color(0xFF17642F);
  Color get aquaInk => const Color(0xFF0B5563);
  Color get blueInk => const Color(0xFF1D4F91);
  Color get creamInk => const Color(0xFF6B4E00);
  Color get peachInk => const Color(0xFF9A3412);

  /// Teal secondary button / accent.
  Color get teal => const Color(0xFF0B5563);

  /// Text on [deepGreen] that is not the main line (8.6:1).
  Color get onDeepMuted => const Color(0xFFBFD6C6);

  /// The soft green-tinted card shadow colour.
  Color get greenShadow => const Color(0x1F0C3B1F);

  /// A white card with the soft green shadow (radius [RiderShape.cardRadius]).
  BoxDecoration cardDecoration({double radius = RiderShape.cardRadius}) =>
      BoxDecoration(
        color: card,
        borderRadius: BorderRadius.circular(radius),
        boxShadow: [
          BoxShadow(
            color: greenShadow,
            blurRadius: 18,
            offset: const Offset(0, 6),
          ),
        ],
      );

  /// A deep-green hero card (white text on it).
  BoxDecoration heroDecoration({double radius = RiderShape.cardRadius}) =>
      BoxDecoration(
        color: deepGreen,
        borderRadius: BorderRadius.circular(radius),
      );

  /// `rider.border.codContainer` on `rider.color.cod.bg`.
  BoxDecoration codDecoration({double radius = 12}) => BoxDecoration(
    color: codBg,
    border: Border.all(color: codBorder, width: borderWidth),
    borderRadius: BorderRadius.circular(radius),
  );

  @override
  RiderColors copyWith({
    Color? surface,
    Color? textPrimary,
    Color? textSecondary,
    Color? onlineBg,
    Color? onlineFg,
    Color? codBg,
    Color? codBorder,
    Color? codText,
    Color? danger,
    Color? onDanger,
    Color? neutralContainer,
  }) => RiderColors(
    surface: surface ?? this.surface,
    textPrimary: textPrimary ?? this.textPrimary,
    textSecondary: textSecondary ?? this.textSecondary,
    onlineBg: onlineBg ?? this.onlineBg,
    onlineFg: onlineFg ?? this.onlineFg,
    codBg: codBg ?? this.codBg,
    codBorder: codBorder ?? this.codBorder,
    codText: codText ?? this.codText,
    danger: danger ?? this.danger,
    onDanger: onDanger ?? this.onDanger,
    neutralContainer: neutralContainer ?? this.neutralContainer,
  );

  @override
  RiderColors lerp(RiderColors? other, double t) {
    if (other == null) return this;
    Color c(Color a, Color b) => Color.lerp(a, b, t)!;
    return RiderColors(
      surface: c(surface, other.surface),
      textPrimary: c(textPrimary, other.textPrimary),
      textSecondary: c(textSecondary, other.textSecondary),
      onlineBg: c(onlineBg, other.onlineBg),
      onlineFg: c(onlineFg, other.onlineFg),
      codBg: c(codBg, other.codBg),
      codBorder: c(codBorder, other.codBorder),
      codText: c(codText, other.codText),
      danger: c(danger, other.danger),
      onDanger: c(onDanger, other.onDanger),
      neutralContainer: c(neutralContainer, other.neutralContainer),
    );
  }
}

/// Redesign shapes and spacing (2026-12-02).
abstract final class RiderShape {
  /// Cards.
  static const cardRadius = 22.0;

  /// Buttons, fields, small tiles.
  static const buttonRadius = 14.0;

  /// Page side padding and card padding.
  static const screenPadding = 20.0;

  /// Space between home sections.
  static const sectionGap = 24.0;

  /// Smallest tap target (riders on bikes, gloves).
  static const minTap = 48.0;
}

/// The app font (SIL OFL 1.1), bundled in `assets/fonts/plus_jakarta_sans`.
const riderFontFamily = 'PlusJakartaSans';

/// The COD container (`rider.color.cod.*`, 2 dp border).
BoxDecoration riderCodDecoration(BuildContext context) =>
    RiderColors.of(context).codDecoration();

/// jivo_core's [JivoTheme] with the rider tweaks: taller buttons with a
/// larger label, high-contrast text, 2 dp outlines and no 12 sp text
/// (RD-05), plus the [RiderColors] extension. Redesign (2026-12-02): Plus
/// Jakarta Sans, a #F3F7F1 page with white 22 dp cards, deep-green app bars
/// and brand-green 14 dp buttons. jivo_core is unchanged; everything is
/// overridden here.
ThemeData buildRiderTheme() {
  const rider = RiderColors.light;
  final green = rider.brandGreen;
  final deep = rider.deepGreen;
  final base = JivoTheme.build(Brightness.light, seed: green);
  const minimumSize = WidgetStatePropertyAll(
    Size(64, kRiderPrimaryActionHeight),
  );
  const textStyle = WidgetStatePropertyAll(
    TextStyle(
      fontFamily: riderFontFamily,
      fontSize: 18,
      fontWeight: FontWeight.w700,
    ),
  );
  final buttonShape = WidgetStatePropertyAll(
    RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(RiderShape.buttonRadius),
    ),
  );
  ButtonStyle tweak(ButtonStyle? style) =>
      (style ?? const ButtonStyle()).copyWith(
        minimumSize: minimumSize,
        textStyle: textStyle,
        shape: buttonShape,
        elevation: const WidgetStatePropertyAll(0),
      );

  // Contrast: white on #17642F is 7.0:1, #0F2A0D on #DDF3E3 is 14:1,
  // #17642F on white is 7.0:1 (AA and AAA).
  final scheme = base.colorScheme.copyWith(
    primary: green,
    onPrimary: Colors.white,
    primaryContainer: rider.mint,
    onPrimaryContainer: const Color(0xFF0F2A0D),
    secondary: rider.yellow,
    onSecondary: rider.onYellow,
    secondaryContainer: rider.cream,
    onSecondaryContainer: rider.onYellow,
    tertiary: rider.teal,
    onTertiary: Colors.white,
    inversePrimary: const Color(0xFF9CD38F),
    surfaceTint: Colors.transparent,
    surface: rider.card,
    surfaceContainerLowest: Colors.white,
    surfaceContainerLow: Colors.white,
    surfaceContainer: Colors.white,
    surfaceContainerHigh: rider.neutralContainer,
    surfaceContainerHighest: const Color(0xFFE1E9DE),
    onSurface: rider.textPrimary,
    onSurfaceVariant: rider.textSecondary,
    outline: rider.textSecondary,
    outlineVariant: const Color(0xFFD5DFD2),
    shadow: deep,
    error: rider.danger,
    onError: rider.onDanger,
  );
  TextStyle? t(TextStyle? s, double size, FontWeight w) =>
      s?.copyWith(fontSize: size, fontWeight: w);
  final tt = base.textTheme;
  final text = tt
      .copyWith(
        headlineMedium: t(tt.headlineMedium, 28, FontWeight.w800),
        headlineSmall: t(tt.headlineSmall, 24, FontWeight.w800),
        titleLarge: t(tt.titleLarge, 22, FontWeight.w800),
        titleMedium: t(tt.titleMedium, 18, FontWeight.w700),
        titleSmall: t(tt.titleSmall, 16, FontWeight.w700),
        bodySmall: tt.bodySmall?.copyWith(fontSize: 14),
        bodyMedium: tt.bodyMedium?.copyWith(fontSize: 16),
        bodyLarge: tt.bodyLarge?.copyWith(fontSize: 18),
        labelLarge: t(tt.labelLarge, 16, FontWeight.w700),
        labelSmall: tt.labelSmall?.copyWith(fontSize: 14),
        labelMedium: tt.labelMedium?.copyWith(fontSize: 14),
      )
      .apply(
        bodyColor: rider.textPrimary,
        displayColor: rider.textPrimary,
        fontFamily: riderFontFamily,
      );

  final outlined = tweak(base.outlinedButtonTheme.style).copyWith(
    foregroundColor: WidgetStatePropertyAll(rider.textPrimary),
    backgroundColor: const WidgetStatePropertyAll(Colors.white),
    side: WidgetStateProperty.resolveWith(
      (states) => BorderSide(
        color: states.contains(WidgetState.disabled)
            ? rider.textSecondary.withValues(alpha: 0.4)
            : rider.textPrimary,
        width: RiderColors.borderWidth,
      ),
    ),
  );
  final filled = tweak(base.filledButtonTheme.style).copyWith(
    backgroundColor: WidgetStateProperty.resolveWith(
      (s) => s.contains(WidgetState.disabled)
          ? green.withValues(alpha: 0.38)
          : green,
    ),
    foregroundColor: const WidgetStatePropertyAll(Colors.white),
  );

  OutlineInputBorder border(Color color, double width) => OutlineInputBorder(
    borderRadius: BorderRadius.circular(RiderShape.buttonRadius),
    borderSide: BorderSide(color: color, width: width),
  );
  const appBarText = TextStyle(
    fontFamily: riderFontFamily,
    fontSize: 20,
    fontWeight: FontWeight.w800,
    color: Colors.white,
  );
  TextStyle font(double size, FontWeight weight, Color color) => TextStyle(
    fontFamily: riderFontFamily,
    fontSize: size,
    fontWeight: weight,
    color: color,
  );

  return base.copyWith(
    colorScheme: scheme,
    scaffoldBackgroundColor: rider.page,
    canvasColor: rider.page,
    textTheme: text,
    primaryTextTheme: base.primaryTextTheme.apply(fontFamily: riderFontFamily),
    extensions: [...base.extensions.values, rider],
    appBarTheme: AppBarTheme(
      backgroundColor: deep,
      foregroundColor: Colors.white,
      elevation: 0,
      scrolledUnderElevation: 0,
      surfaceTintColor: Colors.transparent,
      centerTitle: false,
      toolbarHeight: 60,
      titleTextStyle: appBarText,
      iconTheme: const IconThemeData(color: Colors.white, size: 26),
      actionsIconTheme: const IconThemeData(color: Colors.white, size: 26),
    ),
    cardTheme: CardThemeData(
      color: rider.card,
      surfaceTintColor: Colors.transparent,
      elevation: 2,
      shadowColor: rider.greenShadow,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(RiderShape.cardRadius),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(style: filled),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: tweak(base.elevatedButtonTheme.style).copyWith(
        backgroundColor: WidgetStatePropertyAll(rider.yellow),
        foregroundColor: WidgetStatePropertyAll(rider.onYellow),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(style: outlined),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        foregroundColor: green,
        minimumSize: const Size(48, RiderShape.minTap),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(RiderShape.buttonRadius),
        ),
        textStyle: font(16, FontWeight.w700, green),
      ),
    ),
    chipTheme: ChipThemeData(
      backgroundColor: rider.mint,
      selectedColor: green,
      side: BorderSide.none,
      shape: const StadiumBorder(),
      labelStyle: font(14, FontWeight.w700, rider.textPrimary),
      secondaryLabelStyle: font(14, FontWeight.w700, Colors.white),
      checkmarkColor: Colors.white,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Colors.white,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
      enabledBorder: border(rider.textSecondary, 1.5),
      border: border(rider.textSecondary, 1.5),
      focusedBorder: border(green, 2.5),
      errorBorder: border(rider.danger, 1.5),
      focusedErrorBorder: border(rider.danger, 2.5),
      hintStyle: font(16, FontWeight.w500, rider.textMuted),
      floatingLabelStyle: font(16, FontWeight.w700, green),
      prefixIconColor: rider.textSecondary,
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: Colors.white,
      elevation: 0,
      surfaceTintColor: Colors.transparent,
      height: 68,
      indicatorColor: rider.mint,
      indicatorShape: const StadiumBorder(),
      labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
      iconTheme: WidgetStateProperty.resolveWith(
        (s) => IconThemeData(
          size: 26,
          color: s.contains(WidgetState.selected) ? green : rider.textSecondary,
        ),
      ),
      labelTextStyle: WidgetStateProperty.resolveWith(
        (s) => s.contains(WidgetState.selected)
            ? font(13, FontWeight.w800, green)
            : font(13, FontWeight.w600, rider.textSecondary),
      ),
    ),
    bottomSheetTheme: const BottomSheetThemeData(
      backgroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(
          top: Radius.circular(RiderShape.cardRadius),
        ),
      ),
    ),
    dialogTheme: DialogThemeData(
      backgroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(RiderShape.cardRadius),
      ),
      titleTextStyle: font(22, FontWeight.w800, rider.textPrimary),
      contentTextStyle: font(16, FontWeight.w500, rider.textPrimary),
    ),
    snackBarTheme: SnackBarThemeData(
      behavior: SnackBarBehavior.floating,
      backgroundColor: deep,
      contentTextStyle: font(16, FontWeight.w600, Colors.white),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(RiderShape.buttonRadius),
      ),
    ),
    dividerTheme: const DividerThemeData(color: Color(0xFFE1E9DE)),
    progressIndicatorTheme: ProgressIndicatorThemeData(color: green),
  );
}
