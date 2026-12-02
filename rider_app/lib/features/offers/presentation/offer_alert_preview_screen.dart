import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../app/routes.dart';
import '../../../l10n/app_localizations.dart';
import '../../task/presentation/task_style.dart';
import 'offer_alert_providers.dart';

/// Dev-only stand-in for the P5 offer screen. Opened by the test offer alert
/// (a tap on it), to prove the launch path end to end.
class OfferAlertPreviewScreen extends ConsumerWidget {
  const OfferAlertPreviewScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);

    Future<void> dismiss() async {
      await ref.read(offerAlertNotificationsProvider).dismiss();
      if (!context.mounted) return;
      if (context.canPop()) {
        context.pop();
      } else {
        context.go(Routes.home);
      }
    }

    return PopScope(
      onPopInvokedWithResult: (didPop, _) {
        if (didPop) ref.read(offerAlertNotificationsProvider).dismiss();
      },
      child: Scaffold(
        backgroundColor: TaskPalette.deep,
        body: SafeArea(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Spacer(),
                const Center(
                  child: TaskIconBadge(
                    icon: Icons.delivery_dining,
                    size: 128,
                    background: TaskPalette.yellow,
                    foreground: TaskPalette.onYellow,
                  ),
                ),
                const SizedBox(height: TaskSpace.section),
                Text(
                  l10n.offerPreviewTitle,
                  textAlign: TextAlign.center,
                  style: theme.textTheme.headlineMedium?.copyWith(
                    color: Colors.white,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 12),
                Text(
                  l10n.offerPreviewBody,
                  textAlign: TextAlign.center,
                  style: theme.textTheme.bodyLarge?.copyWith(
                    color: TaskPalette.onDeepMuted,
                  ),
                ),
                const Spacer(),
                FilledButton(
                  style: FilledButton.styleFrom(
                    backgroundColor: TaskPalette.yellow,
                    foregroundColor: TaskPalette.onYellow,
                    minimumSize: const Size.fromHeight(64),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(TaskRadius.button),
                    ),
                  ),
                  onPressed: dismiss,
                  child: Text(l10n.offerPreviewDismiss),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
