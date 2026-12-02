import 'package:flutter/material.dart';

/// Visual tokens for the offer and task screens (rider redesign, same
/// language as the redesigned customer app). Kept local to the feature so
/// the app theme can change in parallel; only looks live here, no logic.
abstract final class TaskPalette {
  /// Headers, hero cards, bottom bars.
  static const deep = Color(0xFF0C3B1F);

  /// Primary buttons, active states.
  static const brand = Color(0xFF17642F);

  /// Key call to action / accents, with [onYellow] text.
  static const yellow = Color(0xFFFFC531);
  static const onYellow = Color(0xFF2B2000);

  static const page = Color(0xFFF3F7F1);
  static const card = Color(0xFFFFFFFF);
  static const text = Color(0xFF10231A);
  static const textSecondary = Color(0xFF4D5F54);
  static const textMuted = Color(0xFF5B6B60);

  static const mint = Color(0xFFDDF3E3);
  static const aqua = Color(0xFFDFF3F6);
  static const blue = Color(0xFFDCEBFF);
  static const cream = Color(0xFFFFEDB8);
  static const peach = Color(0xFFFFE0D6);
  static const teal = Color(0xFF0B5563);

  /// Border of the COD (cash) blocks: dark amber, 2 dp, so the cash amount
  /// keeps its meaning in sunlight.
  static const codBorder = Color(0xFF8A5300);

  /// Dark red for text on [peach].
  static const dangerText = Color(0xFF8C1D18);

  /// Light white for text on [deep].
  static const onDeepMuted = Color(0xFFCFE3D5);
}

abstract final class TaskRadius {
  static const card = 22.0;
  static const button = 14.0;
  static const pill = 999.0;
}

abstract final class TaskSpace {
  static const pad = 20.0;
  static const section = 24.0;
}

/// Soft, green-tinted card shadow.
const List<BoxShadow> taskShadow = [
  BoxShadow(color: Color(0x1A0C3B1F), blurRadius: 18, offset: Offset(0, 6)),
];

/// A white (or tinted) card with the 22 dp radius and soft shadow.
BoxDecoration taskCardDecoration({
  Color color = TaskPalette.card,
  bool shadow = true,
  Color? border,
}) => BoxDecoration(
  color: color,
  borderRadius: BorderRadius.circular(TaskRadius.card),
  border: border == null ? null : Border.all(color: border, width: 2),
  boxShadow: shadow ? taskShadow : null,
);

/// The cash (COD) block: cream with the dark amber 2 dp border.
BoxDecoration taskCodDecoration({double radius = TaskRadius.card}) =>
    BoxDecoration(
      color: TaskPalette.cream,
      borderRadius: BorderRadius.circular(radius),
      border: Border.all(color: TaskPalette.codBorder, width: 2),
    );

/// The theme for these screens, on top of the app's rider theme: page
/// background, deep green header, 14 dp buttons (brand green filled,
/// outlined in deep green), white rounded inputs and 22 dp cards.
ThemeData taskTheme(ThemeData base, {bool yellowPrimary = false}) {
  final label = base.textTheme.titleMedium?.copyWith(
    fontSize: 18,
    fontWeight: FontWeight.w700,
  );
  final buttonShape = RoundedRectangleBorder(
    borderRadius: BorderRadius.circular(TaskRadius.button),
  );
  final filled = FilledButton.styleFrom(
    backgroundColor: yellowPrimary ? TaskPalette.yellow : TaskPalette.brand,
    foregroundColor: yellowPrimary ? TaskPalette.onYellow : Colors.white,
    disabledBackgroundColor: const Color(0xFFDCE3DD),
    disabledForegroundColor: TaskPalette.textMuted,
    minimumSize: const Size(64, 56),
    shape: buttonShape,
    textStyle: label,
  ).merge(base.filledButtonTheme.style);
  final outlined =
      OutlinedButton.styleFrom(
            foregroundColor: TaskPalette.deep,
            backgroundColor: TaskPalette.card,
            minimumSize: const Size(64, 56),
            shape: buttonShape,
            textStyle: label,
          )
          .copyWith(
            side: WidgetStateProperty.resolveWith(
              (states) => BorderSide(
                color: states.contains(WidgetState.disabled)
                    ? TaskPalette.textMuted.withValues(alpha: 0.4)
                    : TaskPalette.brand,
                width: 2,
              ),
            ),
          )
          .merge(base.outlinedButtonTheme.style);
  final text = TextButton.styleFrom(
    foregroundColor: TaskPalette.brand,
    minimumSize: const Size(48, 48),
    shape: buttonShape,
    textStyle: label?.copyWith(fontSize: 16),
  ).merge(base.textButtonTheme.style);
  final inputBorder = OutlineInputBorder(
    borderRadius: BorderRadius.circular(TaskRadius.button),
    borderSide: const BorderSide(color: Color(0xFFB9C8BE), width: 2),
  );
  return base.copyWith(
    scaffoldBackgroundColor: TaskPalette.page,
    appBarTheme: base.appBarTheme.copyWith(
      backgroundColor: TaskPalette.deep,
      foregroundColor: Colors.white,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 0,
      centerTitle: false,
      titleTextStyle: base.textTheme.titleLarge?.copyWith(
        color: Colors.white,
        fontSize: 20,
        fontWeight: FontWeight.w800,
      ),
      iconTheme: const IconThemeData(color: Colors.white, size: 28),
      actionsIconTheme: const IconThemeData(color: Colors.white, size: 28),
    ),
    filledButtonTheme: FilledButtonThemeData(style: filled),
    outlinedButtonTheme: OutlinedButtonThemeData(style: outlined),
    textButtonTheme: TextButtonThemeData(style: text),
    cardTheme: base.cardTheme.copyWith(
      color: TaskPalette.card,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(TaskRadius.card),
      ),
    ),
    inputDecorationTheme: base.inputDecorationTheme.copyWith(
      filled: true,
      fillColor: TaskPalette.card,
      border: inputBorder,
      enabledBorder: inputBorder,
      focusedBorder: inputBorder.copyWith(
        borderSide: const BorderSide(color: TaskPalette.brand, width: 2.5),
      ),
    ),
    dialogTheme: base.dialogTheme.copyWith(
      backgroundColor: TaskPalette.card,
      surfaceTintColor: Colors.transparent,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(TaskRadius.card),
      ),
    ),
    bottomSheetTheme: base.bottomSheetTheme.copyWith(
      backgroundColor: TaskPalette.card,
      surfaceTintColor: Colors.transparent,
      showDragHandle: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(
          top: Radius.circular(TaskRadius.card),
        ),
      ),
    ),
    radioTheme: base.radioTheme.copyWith(
      fillColor: WidgetStateProperty.resolveWith(
        (states) => states.contains(WidgetState.selected)
            ? TaskPalette.brand
            : TaskPalette.textSecondary,
      ),
    ),
    progressIndicatorTheme: base.progressIndicatorTheme.copyWith(
      color: TaskPalette.brand,
    ),
  );
}

/// Applies [taskTheme] to [child].
class TaskThemed extends StatelessWidget {
  const TaskThemed({
    required this.child,
    this.yellowPrimary = false,
    super.key,
  });

  final Widget child;

  /// The primary button is the yellow key CTA (offer Accept).
  final bool yellowPrimary;

  @override
  Widget build(BuildContext context) => Theme(
    data: taskTheme(Theme.of(context), yellowPrimary: yellowPrimary),
    child: child,
  );
}

/// The bottom action area: a white sheet with rounded top corners and a
/// soft shadow, so the actions stand apart from the scrolling content.
class TaskActionSheet extends StatelessWidget {
  const TaskActionSheet({required this.child, super.key});

  final Widget child;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: const BoxDecoration(
      color: TaskPalette.card,
      borderRadius: BorderRadius.vertical(
        top: Radius.circular(TaskRadius.card),
      ),
      boxShadow: [
        BoxShadow(
          color: Color(0x220C3B1F),
          blurRadius: 20,
          offset: Offset(0, -4),
        ),
      ],
    ),
    child: Padding(padding: const EdgeInsets.only(top: 8), child: child),
  );
}

/// A round tinted badge with an icon, used to lead cards and rows.
class TaskIconBadge extends StatelessWidget {
  const TaskIconBadge({
    required this.icon,
    this.background = TaskPalette.mint,
    this.foreground = TaskPalette.deep,
    this.size = 48,
    super.key,
  });

  final IconData icon;
  final Color background;
  final Color foreground;
  final double size;

  @override
  Widget build(BuildContext context) => Container(
    width: size,
    height: size,
    decoration: BoxDecoration(color: background, shape: BoxShape.circle),
    child: Icon(icon, size: size * 0.56, color: foreground),
  );
}

/// A fully rounded label.
class TaskPill extends StatelessWidget {
  const TaskPill({
    required this.child,
    this.background = TaskPalette.mint,
    this.foreground = TaskPalette.deep,
    super.key,
  });

  final Widget child;
  final Color background;
  final Color foreground;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: BoxDecoration(
      color: background,
      borderRadius: BorderRadius.circular(TaskRadius.pill),
    ),
    child: Padding(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
      child: DefaultTextStyle.merge(
        style: TextStyle(
          color: foreground,
          fontSize: 16,
          fontWeight: FontWeight.w700,
        ),
        child: child,
      ),
    ),
  );
}

/// How an end or status screen feels.
enum TaskEndTone { success, neutral, warning, danger }

/// A full-screen end or status message (delivered, cancelled, offer
/// expired, ...): a big icon badge, title and body that scroll, and the
/// actions pinned in a bottom sheet. Success uses the deep green page.
/// The icon is left out above 1.5x text, as in the shared message layout.
class TaskEndView extends StatelessWidget {
  const TaskEndView({
    required this.icon,
    required this.title,
    required this.body,
    required this.actions,
    this.tone = TaskEndTone.neutral,
    super.key,
  });

  final IconData icon;
  final String title;
  final String body;
  final List<Widget> actions;
  final TaskEndTone tone;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final success = tone == TaskEndTone.success;
    final (badgeBg, badgeFg) = switch (tone) {
      TaskEndTone.success => (TaskPalette.yellow, TaskPalette.onYellow),
      TaskEndTone.neutral => (TaskPalette.mint, TaskPalette.deep),
      TaskEndTone.warning => (TaskPalette.cream, TaskPalette.onYellow),
      TaskEndTone.danger => (TaskPalette.peach, TaskPalette.dangerText),
    };
    final showIcon = MediaQuery.textScalerOf(context).scale(10) / 10 <= 1.5;
    final titleColor = success ? Colors.white : TaskPalette.text;
    final bodyColor = success
        ? TaskPalette.onDeepMuted
        : TaskPalette.textSecondary;
    final message = LayoutBuilder(
      builder: (context, constraints) => SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(24, 24, 24, 8),
        child: ConstrainedBox(
          constraints: BoxConstraints(
            minHeight: (constraints.maxHeight - 32).clamp(0, double.infinity),
          ),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (showIcon) ...[
                Center(
                  child: TaskIconBadge(
                    icon: icon,
                    size: 112,
                    background: badgeBg,
                    foreground: badgeFg,
                  ),
                ),
                const SizedBox(height: TaskSpace.section),
              ],
              Text(
                title,
                textAlign: TextAlign.center,
                style: theme.textTheme.headlineSmall?.copyWith(
                  color: titleColor,
                  fontWeight: FontWeight.w800,
                ),
              ),
              const SizedBox(height: 12),
              Text(
                body,
                textAlign: TextAlign.center,
                style: theme.textTheme.bodyLarge?.copyWith(color: bodyColor),
              ),
            ],
          ),
        ),
      ),
    );
    final view = Scaffold(
      backgroundColor: success ? TaskPalette.deep : TaskPalette.page,
      body: SafeArea(
        bottom: actions.isEmpty,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Expanded(child: message),
            if (actions.isNotEmpty)
              TaskActionSheet(
                child: SafeArea(
                  top: false,
                  child: ConstrainedBox(
                    constraints: BoxConstraints(
                      maxHeight: MediaQuery.sizeOf(context).height / 2,
                    ),
                    child: SingleChildScrollView(
                      padding: const EdgeInsets.fromLTRB(20, 8, 20, 16),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          for (var i = 0; i < actions.length; i++) ...[
                            if (i > 0) const SizedBox(height: 12),
                            actions[i],
                          ],
                        ],
                      ),
                    ),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
    return TaskThemed(yellowPrimary: success, child: view);
  }
}
