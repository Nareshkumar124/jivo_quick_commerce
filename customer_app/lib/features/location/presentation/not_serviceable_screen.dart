import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/repositories.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/widgets/state_views.dart';
import '../../launch/presentation/entry_style.dart';
import 'coming_soon_banner.dart';
import 'location_flow.dart';

/// The "We're coming to your area soon!" banner, the location checked, and
/// Notify me and Try another address (`03 §2.3`).
class NotServiceableScreen extends ConsumerStatefulWidget {
  const NotServiceableScreen({this.args, super.key});

  /// Null when opened without a location (e.g. a restored route).
  final NotServiceableArgs? args;

  @override
  ConsumerState<NotServiceableScreen> createState() =>
      _NotServiceableScreenState();
}

class _NotServiceableScreenState extends ConsumerState<NotServiceableScreen> {
  bool _busy = false;
  bool _done = false;

  Future<void> _notify() async {
    final location = widget.args?.location;
    if (location == null) return;
    setState(() => _busy = true);
    try {
      await ref
          .read(serviceabilityRepositoryProvider)
          .notifyMe(location.point, addressText: location.subtitle);
      if (mounted) setState(() => _done = true);
    } catch (error) {
      if (mounted) {
        showMessage(context, describeErrorWithDetails(context, error));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _tryAnother() {
    if (context.canPop()) {
      context.pop();
    } else {
      context.go(Routes.location);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final location = widget.args?.location;
    final cc = context.customerColors;
    return EntryTheme(
      child: Scaffold(
        appBar: AppBar(),
        body: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(CustomerShape.screenPadding),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                ComingSoonBanner(message: widget.args?.serviceability?.message),
                if (location != null) ...[
                  const SizedBox(height: JivoSpacing.lg),
                  DecoratedBox(
                    decoration: ShapeDecoration(
                      color: cc.cardSurface,
                      shape: const StadiumBorder(),
                    ),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(
                        horizontal: JivoSpacing.lg,
                        vertical: JivoSpacing.sm,
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          ExcludeSemantics(
                            child: Icon(
                              Icons.location_on_outlined,
                              size: 18,
                              color: cc.brandGreen,
                            ),
                          ),
                          const SizedBox(width: JivoSpacing.xs),
                          Flexible(
                            child: Text(
                              location.subtitle ??
                                  '${location.title} · ${formatCoordinate(location.point.lat)}, '
                                      '${formatCoordinate(location.point.lng)}',
                              textAlign: TextAlign.center,
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: cc.inkSecondary,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ],
                const SizedBox(height: JivoSpacing.lg),
                Text(
                  l10n.notServiceableBody,
                  textAlign: TextAlign.center,
                  style: entryBodyStyle(context),
                ),
                const SizedBox(height: CustomerShape.sectionGap),
                if (_done)
                  Semantics(
                    liveRegion: true,
                    child: EntryCard(
                      color: cc.mintTint,
                      padding: const EdgeInsets.all(JivoSpacing.lg),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(Icons.check_circle, color: cc.brandGreen),
                          const SizedBox(width: JivoSpacing.sm),
                          Flexible(
                            child: Text(
                              l10n.notifyMeDone,
                              key: const Key('notify-done'),
                              style: TextStyle(
                                color: cc.ink,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  )
                else
                  BusyButton(
                    label: l10n.notifyMe,
                    busy: _busy,
                    onPressed: location == null ? null : _notify,
                  ),
                const SizedBox(height: JivoSpacing.md),
                SizedBox(
                  width: double.infinity,
                  child: OutlinedButton(
                    onPressed: _tryAnother,
                    child: Text(l10n.tryAnotherAddress),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
