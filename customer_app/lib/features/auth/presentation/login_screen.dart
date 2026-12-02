import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/launch_state.dart';
import '../../../app/providers.dart';
import '../../../app/redirect.dart';
import '../../../app/repositories.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/validation/validators.dart';
import '../../../shared/widgets/jivo_wordmark.dart';
import '../../../shared/widgets/state_views.dart';
import '../../cms/data/cms_repository.dart';
import '../../launch/presentation/entry_style.dart';
import '../domain/auth_models.dart';
import 'auth_flow.dart';

/// Login with consent text (`03 §2.2`): phone (+91 validation), email, or
/// a Phone / Email choice, as `GET /auth/methods/` says.
class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  static const phoneFieldKey = Key('login-phone');
  static const emailFieldKey = Key('login-email');
  static const methodToggleKey = Key('login-method');

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _phone = TextEditingController();
  final _email = TextEditingController();
  bool _showInvalid = false;

  @override
  void dispose() {
    _phone.dispose();
    _email.dispose();
    super.dispose();
  }

  Future<void> _submit(LoginMethod method) async {
    final flow = ref.read(authFlowProvider.notifier);
    final bool sent;
    switch (method) {
      case LoginMethod.phone:
        final digits = _phone.text.trim();
        if (!Validators.isMobile(digits)) {
          setState(() => _showInvalid = true);
          return;
        }
        sent = await flow.requestOtp(digits);
      case LoginMethod.email:
        final email = _email.text.trim();
        if (!Validators.isEmail(email)) {
          setState(() => _showInvalid = true);
          return;
        }
        sent = await flow.requestEmailOtp(email);
    }
    if (sent && mounted) context.go(Routes.otp);
  }

  void _onEdited() {
    if (_showInvalid) setState(() => _showInvalid = false);
    ref.read(authFlowProvider.notifier).clearError();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final flow = ref.watch(authFlowProvider);
    final expired =
        ref.watch(sessionProvider).lastSignOutReason ==
        SignOutReason.sessionExpired;
    final policies = ref.watch(launchStateProvider).config?.policies;
    // Without policy links in config/app, the in-app pages (public API):
    // the consent sentence never ends without its links (CA-05).
    final inAppPages = policies == null && ref.watch(cmsAvailableProvider);
    // Loaded at start-up; phone while (rarely) still loading.
    final methods =
        ref.watch(loginMethodsProvider).value ?? LoginMethods.fallback;
    final method = effectiveLoginMethod(
      methods,
      ref.watch(selectedLoginMethodProvider),
    );
    final errorText = _showInvalid
        ? (method == LoginMethod.phone ? l10n.phoneInvalid : l10n.emailInvalid)
        : (flow.error != null
              ? describeErrorWithDetails(context, flow.error!)
              : null);

    final cc = context.customerColors;

    return EntryTheme(
      child: Scaffold(
        body: SafeArea(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(CustomerShape.screenPadding),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (expired) ...[
                  EntryCard(
                    color: cc.warningTint,
                    padding: const EdgeInsets.all(JivoSpacing.lg),
                    child: Row(
                      children: [
                        Icon(Icons.lock_clock_outlined, color: cc.amberInk),
                        const SizedBox(width: JivoSpacing.md),
                        Expanded(
                          child: Text(
                            l10n.sessionExpired,
                            style: TextStyle(color: cc.ink),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: JivoSpacing.lg),
                ],
                _LoginHero(
                  title: l10n.loginTitle,
                  subtitle: method == LoginMethod.phone
                      ? l10n.loginSubtitle
                      : l10n.loginSubtitleEmail,
                ),
                const SizedBox(height: JivoSpacing.lg),
                EntryCard(
                  padding: const EdgeInsets.all(CustomerShape.screenPadding),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      if (methods.length > 1) ...[
                        Semantics(
                          label: l10n.loginWith,
                          child: SegmentedButton<LoginMethod>(
                            key: LoginScreen.methodToggleKey,
                            showSelectedIcon: false,
                            segments: [
                              ButtonSegment(
                                value: LoginMethod.phone,
                                icon: const Icon(Icons.phone_android),
                                label: Text(l10n.loginMethodPhone),
                              ),
                              ButtonSegment(
                                value: LoginMethod.email,
                                icon: const Icon(Icons.mail_outline),
                                label: Text(l10n.loginMethodEmail),
                              ),
                            ],
                            selected: {method},
                            onSelectionChanged: flow.busy
                                ? null
                                : (picked) {
                                    ref
                                        .read(
                                          selectedLoginMethodProvider.notifier,
                                        )
                                        .select(picked.first);
                                    _onEdited();
                                  },
                          ),
                        ),
                        const SizedBox(height: JivoSpacing.lg),
                      ],
                      if (method == LoginMethod.phone)
                        TextField(
                          key: LoginScreen.phoneFieldKey,
                          controller: _phone,
                          // The keyboard opens with the screen (CA-05).
                          autofocus: true,
                          keyboardType: TextInputType.phone,
                          autofillHints: const [
                            AutofillHints.telephoneNumberNational,
                          ],
                          inputFormatters: [
                            FilteringTextInputFormatter.digitsOnly,
                            LengthLimitingTextInputFormatter(10),
                          ],
                          onChanged: (_) => _onEdited(),
                          onSubmitted: (_) => _submit(method),
                          decoration: InputDecoration(
                            labelText: l10n.phoneLabel,
                            prefixText: '${l10n.phonePrefix} ',
                            errorText: errorText,
                            errorMaxLines: 3,
                          ),
                        )
                      else
                        TextField(
                          key: LoginScreen.emailFieldKey,
                          controller: _email,
                          autofocus: true,
                          keyboardType: TextInputType.emailAddress,
                          autofillHints: const [AutofillHints.email],
                          autocorrect: false,
                          textInputAction: TextInputAction.done,
                          inputFormatters: [
                            FilteringTextInputFormatter.deny(RegExp(r'\s')),
                            LengthLimitingTextInputFormatter(254),
                          ],
                          onChanged: (_) => _onEdited(),
                          onSubmitted: (_) => _submit(method),
                          decoration: InputDecoration(
                            labelText: l10n.emailAddressLabel,
                            errorText: errorText,
                            errorMaxLines: 3,
                          ),
                        ),
                      const SizedBox(height: JivoSpacing.lg),
                      BusyButton(
                        label: l10n.getOtp,
                        busy: flow.requesting,
                        onPressed: () => _submit(method),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: JivoSpacing.lg),
                Text(
                  l10n.consentPrefix,
                  textAlign: TextAlign.center,
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: cc.inkSecondary,
                  ),
                ),
                if (policies != null)
                  Wrap(
                    alignment: WrapAlignment.center,
                    children: [
                      _PolicyLink(
                        label: l10n.termsOfService,
                        url: policies.terms,
                      ),
                      _PolicyLink(
                        label: l10n.privacyPolicy,
                        url: policies.privacy,
                      ),
                    ],
                  )
                else if (inAppPages)
                  Wrap(
                    alignment: WrapAlignment.center,
                    children: [
                      TextButton(
                        key: const Key('login-terms'),
                        onPressed: () =>
                            context.push(Routes.page(CmsSlugs.terms)),
                        child: Text(l10n.termsOfService),
                      ),
                      TextButton(
                        key: const Key('login-privacy'),
                        onPressed: () =>
                            context.push(Routes.page(CmsSlugs.privacy)),
                        child: Text(l10n.privacyPolicy),
                      ),
                    ],
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// The deep-green top card: the white wordmark, the title and subtitle.
class _LoginHero extends StatelessWidget {
  const _LoginHero({required this.title, required this.subtitle});

  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    final theme = Theme.of(context);
    return Container(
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
        children: [
          PositionedDirectional(
            end: -28,
            top: -24,
            child: ExcludeSemantics(
              child: Icon(
                Icons.eco_rounded,
                size: 150,
                color: Colors.white.withValues(alpha: 0.06),
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(CustomerShape.screenPadding),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const JivoWordmark(height: 48, color: Colors.white),
                const SizedBox(height: JivoSpacing.lg),
                Semantics(
                  header: true,
                  child: Text(
                    title,
                    style: theme.textTheme.headlineSmall?.copyWith(
                      color: Colors.white,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                ),
                const SizedBox(height: JivoSpacing.sm),
                Text(
                  subtitle,
                  style: theme.textTheme.bodyMedium?.copyWith(
                    color: Colors.white.withValues(alpha: 0.88),
                    height: 1.4,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _PolicyLink extends ConsumerWidget {
  const _PolicyLink({required this.label, required this.url});

  final String label;
  final Uri url;

  @override
  Widget build(BuildContext context, WidgetRef ref) => TextButton(
    onPressed: () async {
      final opened = await ref.read(urlOpenerProvider).open(url);
      if (!opened && context.mounted) {
        showMessage(context, AppLocalizations.of(context).linkOpenFailed);
      }
    },
    child: Text(label),
  );
}
