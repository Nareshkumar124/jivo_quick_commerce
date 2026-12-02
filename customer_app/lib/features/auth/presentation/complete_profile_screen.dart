import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/launch_state.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../launch/presentation/entry_style.dart';
import '../../profile/presentation/profile_form.dart';

/// New users: name (required) and email (optional) (`03 §2.2`). Saving
/// completes the profile and the router moves on.
class CompleteProfileScreen extends ConsumerWidget {
  const CompleteProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final user = ref.watch(launchStateProvider).user;
    final cc = context.customerColors;
    return PopScope(
      canPop: false,
      child: EntryTheme(
        child: Scaffold(
          body: SafeArea(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(CustomerShape.screenPadding),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const SizedBox(height: JivoSpacing.lg),
                  Align(
                    alignment: AlignmentDirectional.centerStart,
                    child: IconWell(
                      icon: Icons.person_outline_rounded,
                      tint: cc.mintTint,
                      iconColor: cc.brandGreen,
                      size: 64,
                    ),
                  ),
                  const SizedBox(height: JivoSpacing.lg),
                  Semantics(
                    header: true,
                    child: Text(
                      l10n.completeProfileTitle,
                      style: entryTitleStyle(context),
                    ),
                  ),
                  const SizedBox(height: JivoSpacing.sm),
                  Text(
                    l10n.completeProfileSubtitle,
                    style: entryBodyStyle(context),
                  ),
                  const SizedBox(height: CustomerShape.sectionGap),
                  EntryCard(
                    padding: const EdgeInsets.all(CustomerShape.screenPadding),
                    child: ProfileForm(
                      buttonLabel: l10n.continueLabel,
                      initialName: user?.name ?? '',
                      initialEmail: user?.email,
                      emailLocked: user?.emailLocked ?? false,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
