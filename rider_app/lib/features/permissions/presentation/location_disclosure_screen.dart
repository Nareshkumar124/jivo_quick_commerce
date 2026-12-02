import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../l10n/app_localizations.dart';
import '../../launch/presentation/entry_style.dart';

/// Prominent disclosure for background location (Google Play User Data
/// policy). Shown in the normal app flow, before any location permission
/// request, and needs an explicit "Continue". Pops `true` when accepted.
///
/// The wording follows Play's required pattern: "[app] collects location data
/// to enable [features] even when the app is closed or not in use."
/// The consent button is affirmative ("I agree, turn on location", UX audit
/// RD-13). "Calculate your distance pay" stays out of the purposes until the
/// backend confirms whether pay uses the GPS trail (Play rejects purposes the
/// app does not have).
/// TODO(jivo-legal): review the text with the privacy policy (P7); the app
/// name must match the Play listing (D-11).
class LocationDisclosureScreen extends StatelessWidget {
  const LocationDisclosureScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);

    return EntryTheme(
      child: Scaffold(
        body: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Expanded(
              child: ListView(
                padding: EdgeInsets.zero,
                children: [
                  EntryHero(
                    safeTop: true,
                    leading: const EntryIconBadge(
                      icon: Icons.my_location,
                      size: 72,
                      background: EntryColors.yellow,
                      foreground: EntryColors.onYellow,
                    ),
                    title: l10n.disclosureTitle,
                  ),
                  Padding(
                    padding: const EdgeInsets.all(EntryMetrics.padding),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Text(
                          l10n.disclosureBody,
                          style: theme.textTheme.bodyLarge?.copyWith(
                            color: EntryColors.ink,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: EntryMetrics.padding),
                        EntryCard(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 16,
                            vertical: 8,
                          ),
                          child: Column(
                            children: [
                              _Point(
                                icon: Icons.toggle_on,
                                tint: EntryColors.mint,
                                text: l10n.disclosureOnlineOnly,
                              ),
                              _Point(
                                icon: Icons.notifications_active,
                                tint: EntryColors.cream,
                                text: l10n.disclosureNotification,
                              ),
                              _Point(
                                icon: Icons.share_location,
                                tint: EntryColors.aqua,
                                text: l10n.disclosureSharing,
                              ),
                              _Point(
                                icon: Icons.settings_suggest,
                                tint: EntryColors.blue,
                                text: l10n.disclosureNextSteps,
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            EntryActionBar(
              child: SafeArea(
                top: false,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    FilledButton(
                      key: const Key('disclosure-accept'),
                      onPressed: () => context.pop(true),
                      child: Text(l10n.disclosureAccept),
                    ),
                    const SizedBox(height: 8),
                    TextButton(
                      key: const Key('disclosure-decline'),
                      onPressed: () => context.pop(false),
                      child: Text(l10n.disclosureDecline),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Point extends StatelessWidget {
  const _Point({required this.icon, required this.tint, required this.text});

  final IconData icon;
  final Color tint;
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 10),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        EntryIconBadge(
          icon: icon,
          size: 44,
          background: tint,
          foreground: EntryColors.deepGreen,
        ),
        const SizedBox(width: 14),
        Expanded(
          child: Text(
            text,
            style: Theme.of(context).textTheme.bodyLarge
                ?.copyWith(color: EntryColors.ink),
          ),
        ),
      ],
    ),
  );
}
