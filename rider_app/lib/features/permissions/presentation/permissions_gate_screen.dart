import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../app/routes.dart';
import '../../../app/theme.dart';
import '../../../l10n/app_localizations.dart';
import '../../launch/presentation/entry_style.dart';
import '../domain/permission_gate.dart';
import 'permissions_gate_controller.dart';

/// Permissions checklist the rider must clear before going online (04 §2.1).
/// One primary action at a time: the button always fixes the next missing
/// item. Every row is read live from the OS each time the screen is shown
/// and on every return to the app (from a settings page or elsewhere): an
/// earlier answer is never shown as current (device test 2026-11-17).
class PermissionsGateScreen extends ConsumerStatefulWidget {
  const PermissionsGateScreen({super.key});

  @override
  ConsumerState<PermissionsGateScreen> createState() =>
      _PermissionsGateScreenState();
}

class _PermissionsGateScreenState extends ConsumerState<PermissionsGateScreen> {
  late final AppLifecycleListener _lifecycle;

  /// The first live read since this screen opened has answered. Until then
  /// a spinner shows, never the evaluation an earlier screen left behind.
  bool _fresh = false;

  PermissionsGateController get _controller =>
      ref.read(permissionsGateControllerProvider.notifier);

  @override
  void initState() {
    super.initState();
    _lifecycle = AppLifecycleListener(onResume: _recheck);
    _recheck();
  }

  void _recheck() {
    unawaited(
      _controller
          .refresh()
          .then<void>((_) {}, onError: (Object _) {})
          .whenComplete(() {
            if (mounted && !_fresh) setState(() => _fresh = true);
          }),
    );
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    super.dispose();
  }

  Future<void> _onPrimary(GateEvaluation evaluation) async {
    final next = evaluation.next;
    if (next == null) {
      if (context.canPop()) context.pop();
      return;
    }
    await _fixItem(next);
  }

  Future<void> _fixItem(GateItem next) async {
    // A location row tapped before the disclosure shows the disclosure
    // first (Play prominent disclosure precedes every location prompt).
    final locationPrompt =
        !next.blocked &&
        (next.step == GateStep.locationWhenInUse ||
            next.step == GateStep.locationAlways);
    if (next.step == GateStep.disclosure ||
        (locationPrompt && !_controller.disclosureSatisfied)) {
      final accepted = await context.push<bool>(Routes.disclosure);
      if (accepted ?? false) {
        await _controller.acceptDisclosure();
      } else {
        _controller.declineDisclosure();
      }
      return;
    }
    await _controller.fix(next);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final gate = ref.watch(permissionsGateControllerProvider);
    final notices = ref.watch(gateNoticesProvider);

    return EntryTheme(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.permissionsTitle)),
        body: switch (gate) {
          _ when !_fresh => const Center(child: CircularProgressIndicator()),
          AsyncData(:final value) => _GateBody(
            evaluation: value,
            notices: notices,
            onPrimary: () => _onPrimary(value),
            onFixItem: _fixItem,
            onOpenAppSettings: _controller.openAppSettings,
            onOpenLocationAlwaysSettings:
                _controller.openLocationAlwaysSettings,
            batteryTipSkipped: ref.watch(batteryTipSkippedProvider),
            onOpenBatterySettings: _controller.openBatteryOptimisationSettings,
            onSkipBatteryTip: _controller.skipBatteryTip,
          ),
          AsyncError() => Center(
            child: Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(l10n.permissionsLoadError),
                  const SizedBox(height: 16),
                  FilledButton(
                    onPressed: _controller.refresh,
                    child: Text(l10n.retry),
                  ),
                ],
              ),
            ),
          ),
          _ => const Center(child: CircularProgressIndicator()),
        },
      ),
    );
  }
}

class _GateBody extends StatelessWidget {
  const _GateBody({
    required this.evaluation,
    required this.notices,
    required this.onPrimary,
    required this.onFixItem,
    required this.onOpenAppSettings,
    required this.onOpenLocationAlwaysSettings,
    required this.batteryTipSkipped,
    required this.onOpenBatterySettings,
    required this.onSkipBatteryTip,
  });

  final GateEvaluation evaluation;
  final GateNotices notices;
  final VoidCallback onPrimary;
  final void Function(GateItem item) onFixItem;
  final VoidCallback onOpenAppSettings;
  final VoidCallback onOpenLocationAlwaysSettings;
  final bool batteryTipSkipped;
  final VoidCallback onOpenBatterySettings;
  final VoidCallback onSkipBatteryTip;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final next = evaluation.next;
    final oem = evaluation.oemBrand;

    return SafeArea(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(
            child: ListView(
              padding: const EdgeInsets.all(EntryMetrics.padding),
              children: [
                Text(
                  next == null ? l10n.permissionsAllSet : l10n.permissionsIntro,
                  style: Theme.of(context).textTheme.bodyLarge?.copyWith(
                    color: EntryColors.ink,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 12),
                if (next == null)
                  const SizedBox.shrink()
                else if (next.step == GateStep.disclosure &&
                    notices.disclosureDeclined)
                  _NoticeCard(
                    key: const Key('gate-disclosure-declined'),
                    title: l10n.disclosureDeclinedTitle,
                    body: l10n.disclosureDeclinedBody,
                  )
                else if (next.step == GateStep.locationAlways &&
                    !next.blocked &&
                    notices.alwaysNotChosen)
                  _NoticeCard(
                    key: const Key('gate-always-not-chosen'),
                    title: l10n.gateAlwaysNotChosenTitle,
                    body: l10n.gateAlwaysNotChosenBody,
                    action: l10n.gateOpenAppSettings,
                    actionKey: const Key('gate-open-app-settings'),
                    onAction: onOpenLocationAlwaysSettings,
                  ),
                EntryCard(
                  margin: const EdgeInsets.only(top: 8),
                  padding: const EdgeInsets.symmetric(
                    horizontal: 16,
                    vertical: 4,
                  ),
                  child: Column(
                    children: [
                      for (final (i, item) in evaluation.items.indexed) ...[
                        if (i > 0) const Divider(height: 1),
                        _GateRow(item: item, onTap: () => onFixItem(item)),
                      ],
                    ],
                  ),
                ),
                // Optional (Play policy): never blocks going online, and the
                // rider can skip it.
                if (evaluation.batteryTip && !batteryTipSkipped)
                  _AdvisoryCard(
                    key: const Key('gate-battery-tip'),
                    icon: Icons.battery_saver,
                    title: l10n.batteryTipTitle,
                    body: l10n.batteryTipBody,
                    action: l10n.batteryTipAction,
                    actionKey: const Key('gate-battery-open'),
                    onAction: onOpenBatterySettings,
                    secondaryAction: l10n.batteryTipSkip,
                    secondaryKey: const Key('gate-battery-skip'),
                    onSecondary: onSkipBatteryTip,
                  ),
                if (oem != null)
                  // TODO(P5): replace with per-model guidance verified on the
                  // real-device matrix (10 §4); these are placeholders.
                  _AdvisoryCard(
                    icon: Icons.battery_alert,
                    title: l10n.oemTitle,
                    body: switch (oem) {
                      OemBrand.xiaomi => l10n.oemXiaomi,
                      OemBrand.oppo => l10n.oemOppo,
                      OemBrand.vivo => l10n.oemVivo,
                      OemBrand.realme => l10n.oemRealme,
                      OemBrand.oneplus => l10n.oemOneplus,
                    },
                    action: l10n.oemAction,
                    onAction: onOpenAppSettings,
                  ),
              ],
            ),
          ),
          EntryActionBar(
            child: FilledButton(
              key: const Key('gate-primary'),
              onPressed: onPrimary,
              child: Text(_primaryLabel(l10n, next)),
            ),
          ),
        ],
      ),
    );
  }

  static String _primaryLabel(AppLocalizations l10n, GateItem? next) {
    if (next == null) return l10n.done;
    if (next.blocked) return l10n.gateActionOpenSettings;
    if (next.approximate) return l10n.gateActionLocationPrecise;
    return switch (next.step) {
      GateStep.disclosure => l10n.gateActionDisclosure,
      GateStep.locationWhenInUse => l10n.gateActionLocationWhenInUse,
      GateStep.locationAlways => l10n.gateActionLocationAlways,
      GateStep.notifications => l10n.gateActionNotifications,
      GateStep.gps => l10n.gateActionGps,
    };
  }
}

class _GateRow extends StatelessWidget {
  const _GateRow({required this.item, this.onTap});

  final GateItem item;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final (title, hint) = switch (item.step) {
      GateStep.disclosure => (
        l10n.gateStepDisclosure,
        l10n.gateStepDisclosureHint,
      ),
      GateStep.locationWhenInUse => (
        l10n.gateStepLocationWhenInUse,
        item.approximate
            ? l10n.gateStepLocationPreciseHint
            : l10n.gateStepLocationWhenInUseHint,
      ),
      GateStep.locationAlways => (
        l10n.gateStepLocationAlways,
        l10n.gateStepLocationAlwaysHint,
      ),
      GateStep.notifications => (
        l10n.gateStepNotifications,
        l10n.gateStepNotificationsHint,
      ),
      GateStep.gps => (l10n.gateStepGps, l10n.gateStepGpsHint),
    };
    final rc = RiderColors.of(context);
    final (icon, color, status) = item.done
        ? (Icons.check_circle, rc.onlineBg, l10n.gateStatusDone)
        : item.blocked
        ? (Icons.block, rc.danger, l10n.gateStatusBlocked)
        : (
            Icons.radio_button_unchecked,
            rc.textSecondary,
            l10n.gateStatusNeeded,
          );

    return ListTile(
      key: Key('gate-row-${item.step.name}'),
      contentPadding: EdgeInsets.zero,
      minTileHeight: kRiderListRowMin,
      onTap: item.done ? null : onTap,
      leading: Icon(icon, color: color, size: 32),
      title: Text(
        title,
        style: const TextStyle(
          color: EntryColors.ink,
          fontSize: 17,
          fontWeight: FontWeight.w700,
        ),
      ),
      subtitle: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon, size: 20, color: color),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  status,
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.w600,
                    color: rc.textPrimary,
                  ),
                ),
              ),
            ],
          ),
          if (!item.done)
            Text(hint, style: const TextStyle(color: EntryColors.inkSecondary)),
        ],
      ),
    );
  }
}

/// Why the next step is still open, in the rider's terms, with the way out.
class _NoticeCard extends StatelessWidget {
  const _NoticeCard({
    super.key,
    required this.title,
    required this.body,
    this.action,
    this.actionKey,
    this.onAction,
  });

  final String title;
  final String body;
  final String? action;
  final Key? actionKey;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    return EntryCard(
      color: EntryColors.peach,
      margin: const EdgeInsets.symmetric(vertical: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            title,
            style: Theme.of(context).textTheme.titleMedium
                ?.copyWith(color: EntryColors.ink, fontWeight: FontWeight.w800),
          ),
          const SizedBox(height: 8),
          Text(body, style: const TextStyle(color: EntryColors.ink)),
          if (action != null) ...[
            const SizedBox(height: 12),
            OutlinedButton(
              key: actionKey,
              onPressed: onAction,
              child: Text(action!),
            ),
          ],
        ],
      ),
    );
  }
}

class _AdvisoryCard extends StatelessWidget {
  const _AdvisoryCard({
    super.key,
    required this.icon,
    required this.title,
    required this.body,
    required this.action,
    required this.onAction,
    this.actionKey,
    this.secondaryAction,
    this.secondaryKey,
    this.onSecondary,
  });

  final IconData icon;
  final String title;
  final String body;
  final String action;
  final VoidCallback onAction;
  final Key? actionKey;

  /// A second, quieter choice (for example "Skip").
  final String? secondaryAction;
  final Key? secondaryKey;
  final VoidCallback? onSecondary;

  @override
  Widget build(BuildContext context) => EntryCard(
    color: EntryColors.cream,
    margin: const EdgeInsets.only(top: 16),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            EntryIconBadge(
              icon: icon,
              size: 44,
              background: EntryColors.yellow,
              foreground: EntryColors.onYellow,
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                title,
                style: Theme.of(context).textTheme.titleMedium?.copyWith(
                  color: EntryColors.ink,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        Text(body, style: const TextStyle(color: EntryColors.ink)),
        const SizedBox(height: 12),
        OutlinedButton(
          key: actionKey,
          onPressed: onAction,
          child: Text(action),
        ),
        if (secondaryAction != null) ...[
          const SizedBox(height: 4),
          TextButton(
            key: secondaryKey,
            style: TextButton.styleFrom(minimumSize: const Size(0, 48)),
            onPressed: onSecondary,
            child: Text(secondaryAction!),
          ),
        ],
      ],
    ),
  );
}
