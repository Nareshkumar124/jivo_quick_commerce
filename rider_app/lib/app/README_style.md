# Rider app style (redesign 2026-12-02)

Same language as customer_app home v3. UI only: never change providers, controllers, routes, Keys or l10n.

- **Colours:** `final c = RiderColors.of(context);` (in `app/theme.dart`). Use `c.deepGreen` (headers, hero cards, bottom bars, white text), `c.brandGreen` (primary/active), `c.yellow` + `c.onYellow` (the one key CTA), `c.page` (scaffold, already the theme default), `c.card` (white), `c.textPrimary` / `c.textSecondary` / `c.textMuted`, `c.onDeepMuted` (secondary text on deep green).
- **Tints + their icon inks:** `mint/mintInk`, `aqua/aquaInk`, `blue/blueInk`, `cream/creamInk`, `peach/peachInk`; `c.teal` for a secondary accent. Danger icons: `c.danger` on `c.peach`.
- **Meaning colours stay:** `onlineBg` (= brand green), COD = `c.codDecoration()` / `riderCodDecoration(context)` (cream + amber 2 dp border), `danger`.
- **Shapes:** `RiderShape.cardRadius` 22, `buttonRadius` 14, pills `StadiumBorder()` / radius 999, `screenPadding` 20, `sectionGap` 24, `minTap` 48. Primary actions ≥ `kRiderPrimaryActionHeight` (56), offer accept `kRiderAcceptHeight` (64).
- **Decorations:** `c.cardDecoration()` (white + soft green shadow), `c.heroDecoration()` (deep green). Don't put a ListTile/InkWell inside a coloured DecoratedBox; use `RiderCard` (a Material).
- **Widgets** (`shared/widgets/rider_ui.dart`): `RiderCard`, `RiderIconWell(icon, background: c.mint, foreground: c.mintInk)`, `RiderSectionTitle(text, trailing:)`, `RiderBottomActionBar(child:)` (deep-green bottom bar, SafeArea inside; use for a screen's one primary action).
- **Font:** Plus Jakarta Sans is the theme default (`riderFontFamily`). If you write a raw `TextStyle(...)` for a button `textStyle`, add `fontFamily: riderFontFamily`; plain `Text` styles inherit it.
- **Theme defaults already set:** deep-green AppBar (white title/icons), brand-green FilledButton (56 dp, radius 14), ElevatedButton = yellow CTA, white OutlinedButton with 2 dp dark border, white 14-radius inputs, mint chips, white bottom sheets/dialogs (radius 22), deep-green floating SnackBar. Prefer theme defaults over per-widget colours.
- **On deep green:** primary CTA = yellow FilledButton (`backgroundColor: c.yellow, foregroundColor: c.onYellow`); secondary = OutlinedButton with white side/foreground, transparent background.
- **Contrast:** riders are outdoors. Body text ≥ 16 sp, no text below 14 sp, text pairs ≥ 4.5:1 (most ≥ 7:1). Never use tints as text colours.
- Reference implementation: `features/shift/presentation/home_screen.dart` and `online_toggle.dart`.
- Tests: keep Keys; if a test taps something the taller layout moved below the fold, add `tester.ensureVisible(...)` before the tap.
