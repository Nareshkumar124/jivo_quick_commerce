import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../launch/presentation/entry_style.dart';
import 'location_options.dart';

/// Location permission / detect screen (`03 §3` #11): detect with GPS, pick
/// on the map, or choose a saved address.
class LocationScreen extends StatelessWidget {
  const LocationScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final cc = context.customerColors;
    return EntryTheme(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.selectLocation)),
        body: ListView(
          padding: const EdgeInsets.only(bottom: CustomerShape.sectionGap),
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(
                CustomerShape.screenPadding,
                JivoSpacing.sm,
                CustomerShape.screenPadding,
                CustomerShape.sectionGap,
              ),
              child: Column(
                children: [
                  IconWell(
                    icon: Icons.location_on,
                    tint: cc.mintTint,
                    iconColor: cc.brandGreen,
                    size: 80,
                  ),
                  const SizedBox(height: JivoSpacing.lg),
                  Semantics(
                    header: true,
                    child: Text(
                      l10n.locationPrompt,
                      style: entryTitleStyle(context),
                      textAlign: TextAlign.center,
                    ),
                  ),
                ],
              ),
            ),
            LocationOptions(onChosen: () => context.go(Routes.home)),
          ],
        ),
      ),
    );
  }
}
