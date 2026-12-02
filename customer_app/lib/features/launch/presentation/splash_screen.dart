import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/widgets/jivo_wordmark.dart';
import '../../../app/theme.dart';
import 'entry_style.dart';
import 'launch_controller.dart';

/// Loads `config/app` (and the user when signed in); the router then moves
/// on (`03 §2.1`). Errors show with Retry.
class SplashScreen extends ConsumerWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final status = ref.watch(splashControllerProvider);

    final cc = context.customerColors;

    return EntryTheme(
      child: Scaffold(
        body: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(CustomerShape.screenPadding),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Semantics(
                    header: true,
                    child: EntryCard(
                      padding: const EdgeInsets.symmetric(
                        horizontal: JivoSpacing.xxl,
                        vertical: JivoSpacing.xl,
                      ),
                      child: const JivoWordmark(height: 88),
                    ),
                  ),
                  const SizedBox(height: JivoSpacing.xxl),
                  if (status.hasError && !status.isLoading) ...[
                    IconWell(
                      icon: Icons.cloud_off_rounded,
                      tint: cc.peachTint,
                      iconColor: cc.peachInk,
                      size: 64,
                    ),
                    const SizedBox(height: JivoSpacing.lg),
                    Text(
                      l10n.splashFailedTitle,
                      textAlign: TextAlign.center,
                      style: theme.textTheme.titleMedium?.copyWith(
                        color: cc.ink,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(height: JivoSpacing.sm),
                    Text(
                      describeErrorWithDetails(context, status.error!),
                      textAlign: TextAlign.center,
                      style: entryBodyStyle(context),
                    ),
                    const SizedBox(height: CustomerShape.sectionGap),
                    SizedBox(
                      width: double.infinity,
                      child: FilledButton(
                        onPressed: () =>
                            ref.invalidate(splashControllerProvider),
                        child: Text(l10n.retry),
                      ),
                    ),
                  ] else ...[
                    const ExcludeSemantics(child: CircularProgressIndicator()),
                    const SizedBox(height: JivoSpacing.lg),
                    Text(
                      l10n.splashChecking,
                      textAlign: TextAlign.center,
                      style: entryBodyStyle(context),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
