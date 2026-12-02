import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/launch_state.dart';
import '../../../app/providers.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/widgets/jivo_wordmark.dart';
import 'entry_style.dart';

/// Three brand slides on first launch, skippable (`03 §2.1`).
class OnboardingScreen extends ConsumerStatefulWidget {
  const OnboardingScreen({super.key});

  @override
  ConsumerState<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends ConsumerState<OnboardingScreen> {
  final _controller = PageController();
  int _page = 0;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _finish() async {
    await ref.read(appFlagsProvider).markOnboardingSeen();
    ref.read(launchStateProvider).markOnboardingSeen();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final slides = [
      (
        Icons.local_shipping_outlined,
        l10n.onboardingTitle1,
        l10n.onboardingBody1,
      ),
      (Icons.verified_outlined, l10n.onboardingTitle2, l10n.onboardingBody2),
      (Icons.location_on_outlined, l10n.onboardingTitle3, l10n.onboardingBody3),
    ];
    final last = _page == slides.length - 1;
    final cc = context.customerColors;

    return EntryTheme(
      child: Scaffold(
        body: SafeArea(
          child: Column(
            children: [
              Padding(
                padding: const EdgeInsetsDirectional.only(
                  start: CustomerShape.screenPadding,
                  end: JivoSpacing.sm,
                  top: JivoSpacing.sm,
                ),
                child: Row(
                  children: [
                    const JivoWordmark(height: 36),
                    const Spacer(),
                    TextButton(
                      onPressed: _finish,
                      style: TextButton.styleFrom(
                        shape: const StadiumBorder(),
                        backgroundColor: cc.cardSurface,
                        padding: const EdgeInsets.symmetric(
                          horizontal: JivoSpacing.lg,
                        ),
                      ),
                      child: Text(l10n.onboardingSkip),
                    ),
                  ],
                ),
              ),
              Expanded(
                child: PageView(
                  controller: _controller,
                  onPageChanged: (page) => setState(() => _page = page),
                  children: [
                    for (final (icon, title, body) in slides)
                      SingleChildScrollView(
                        padding: const EdgeInsets.all(
                          CustomerShape.screenPadding,
                        ),
                        child: Column(
                          children: [
                            const SizedBox(height: JivoSpacing.md),
                            _SlideHero(icon: icon),
                            const SizedBox(height: CustomerShape.sectionGap),
                            Semantics(
                              header: true,
                              child: Text(
                                title,
                                style: entryTitleStyle(context),
                                textAlign: TextAlign.center,
                              ),
                            ),
                            const SizedBox(height: JivoSpacing.md),
                            Text(
                              body,
                              style: theme.textTheme.bodyLarge?.copyWith(
                                color: cc.inkSecondary,
                                height: 1.45,
                              ),
                              textAlign: TextAlign.center,
                            ),
                          ],
                        ),
                      ),
                  ],
                ),
              ),
              // Page dots: decoration only.
              ExcludeSemantics(
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    for (var i = 0; i < slides.length; i++)
                      AnimatedContainer(
                        duration: const Duration(milliseconds: 200),
                        margin: const EdgeInsets.symmetric(horizontal: 3),
                        width: i == _page ? 22 : 8,
                        height: 8,
                        decoration: BoxDecoration(
                          color: i == _page ? cc.brandGreen : cc.mintTint,
                          borderRadius: BorderRadius.circular(4),
                        ),
                      ),
                  ],
                ),
              ),
              Padding(
                padding: const EdgeInsets.all(CustomerShape.screenPadding),
                child: SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    onPressed: last
                        ? _finish
                        : () => _controller.nextPage(
                            duration: const Duration(milliseconds: 250),
                            curve: Curves.easeOut,
                          ),
                    child: Text(
                      last ? l10n.onboardingStart : l10n.onboardingNext,
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// The slide's picture: a deep-green card with the icon on a yellow disc.
class _SlideHero extends StatelessWidget {
  const _SlideHero({required this.icon});

  final IconData icon;

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    return ExcludeSemantics(
      child: Container(
        width: double.infinity,
        height: 220,
        decoration: BoxDecoration(
          color: cc.deepGreen,
          borderRadius: BorderRadius.circular(CustomerShape.cardRadius),
          boxShadow: [
            BoxShadow(
              color: cc.greenShadow,
              blurRadius: 18,
              offset: const Offset(0, 8),
            ),
          ],
        ),
        clipBehavior: Clip.antiAlias,
        child: Stack(
          alignment: Alignment.center,
          children: [
            Positioned(
              right: -30,
              top: -30,
              child: Icon(
                icon,
                size: 160,
                color: Colors.white.withValues(alpha: 0.06),
              ),
            ),
            Container(
              width: 112,
              height: 112,
              decoration: BoxDecoration(
                color: cc.yellow,
                shape: BoxShape.circle,
              ),
              child: Icon(icon, size: 56, color: cc.onYellow),
            ),
          ],
        ),
      ),
    );
  }
}
