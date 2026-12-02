import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/launch_state.dart';
import '../../../app/providers.dart';
import '../../../app/redirect.dart';
import '../../../app/theme.dart';
import '../../../app/repositories.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/formatting/formatters.dart';
import '../../../shared/widgets/state_views.dart';
import '../../auth/presentation/auth_flow.dart';
import '../../cms/data/cms_repository.dart';
import '../../cms/presentation/policy_links.dart';
import '../../notifications/presentation/inbox_screen.dart';
import '../../referral/presentation/referral_controller.dart';
import '../../referral/presentation/referral_screen.dart'
    show referralHeadlineText, referralRewardLabel;
import '../../auth/domain/auth_models.dart';
import '../domain/user_profile.dart';
import 'profile_controllers.dart';
import 'account_style.dart';
import 'profile_form.dart';

/// Account (`03 §2.11`): profile, addresses, legal, version, logout, delete.
class AccountScreen extends ConsumerWidget {
  const AccountScreen({super.key});

  Future<void> _logout(BuildContext context, WidgetRef ref) async {
    final l10n = AppLocalizations.of(context);
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        content: Text(l10n.logoutConfirm),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: Text(l10n.cancel),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: Text(l10n.logout),
          ),
        ],
      ),
    );
    if (confirmed ?? false) await ref.read(logoutProvider)();
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final user = ref.watch(currentUserProvider);
    final policies = ref.watch(launchStateProvider).config?.policies;
    final version = ref.watch(clientInfoProvider).appVersion;
    final opener = ref.read(urlOpenerProvider);
    final inAppPages = ref.watch(cmsAvailableProvider);
    final showAbout = ref.watch(appEnvProvider).flavor != Flavor.prod;

    final cc = context.customerColors;
    const pad = CustomerShape.screenPadding;
    final tints = accountTints(cc);
    var rowIndex = 0;
    AccountTint nextTint() => tints[rowIndex++ % tints.length];

    return AccountPageTheme(
      child: Scaffold(
        appBar: AppBar(
          title: Text(l10n.accountTitle),
          backgroundColor: cc.deepGreen,
          foregroundColor: Colors.white,
          iconTheme: const IconThemeData(color: Colors.white),
          titleTextStyle: Theme.of(context).appBarTheme.titleTextStyle
              ?.copyWith(color: Colors.white),
          systemOverlayStyle: customerSystemUiStyle,
        ),
        body: switch (user) {
          AsyncData(:final value) => ListView(
            padding: const EdgeInsets.only(bottom: JivoSpacing.xl),
            children: [
              _ProfileHeader(user: value),
              const SizedBox(height: CustomerShape.sectionGap),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: pad),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: _QuickTile(
                            key: const Key('account-orders'),
                            icon: Icons.receipt_long_outlined,
                            tint: cc.blueTint,
                            color: cc.blueInk,
                            label: l10n.myOrders,
                            onTap: () => context.push(Routes.orders),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: _QuickTile(
                            key: const Key('account-my-coupons'),
                            icon: Icons.card_giftcard_outlined,
                            tint: cc.creamTint,
                            color: cc.amberInk,
                            label: l10n.rewardsTitle,
                            onTap: () => context.push(Routes.myCoupons),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          // Help & support (was a second "Refer a friend"
                          // entry; the invite strip below is the only way to
                          // the referral page).
                          child: _QuickTile(
                            key: const Key('account-help'),
                            icon: Icons.support_agent,
                            tint: cc.peachTint,
                            color: cc.peachInk,
                            label: l10n.helpTitle,
                            onTap: () => context.push(Routes.help),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: _QuickTile(
                            key: const Key('account-addresses'),
                            icon: Icons.location_on_outlined,
                            tint: cc.mintTint,
                            color: cc.brandGreen,
                            label: l10n.addresses,
                            onTap: () => context.push(Routes.addresses),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: CustomerShape.sectionGap),
                    const _ReferralStrip(),
                    const SizedBox(height: CustomerShape.sectionGap),
                    _Group(
                      children: [
                        _Row(
                          key: const Key('account-notifications'),
                          icon: Icons.notifications_none,
                          tint: nextTint(),
                          label: l10n.notificationsTitle,
                          trailing: const InboxUnreadBadge(),
                          onTap: () => context.push(Routes.notifications),
                        ),
                        // The launch policy pages (Play Store, 2026-11-28).
                        // About has no page on the production server, so
                        // only dev and staging list it.
                        if (inAppPages)
                          for (final (label, slug, icon) in [
                            if (showAbout)
                              (
                                l10n.aboutJivo,
                                CmsSlugs.about,
                                Icons.info_outline,
                              ),
                            ..._policyRows(l10n),
                          ])
                            _Row(
                              key: Key('legal-$slug'),
                              icon: icon,
                              tint: nextTint(),
                              label: label,
                              onTap: () => context.push(Routes.page(slug)),
                            )
                        else if (policies != null)
                          for (final (label, slug, icon) in _policyRows(l10n))
                            if (policies.forSlug(slug) case final url?)
                              _Row(
                                icon: icon,
                                tint: nextTint(),
                                label: label,
                                trailing: Icon(
                                  Icons.open_in_new,
                                  size: 18,
                                  color: cc.inkSecondary,
                                ),
                                onTap: () => opener.open(url),
                              ),
                      ],
                    ),
                    const SizedBox(height: CustomerShape.sectionGap),
                    _Group(
                      children: [
                        _Row(
                          key: const Key('account-logout'),
                          icon: Icons.logout,
                          tint: (tint: cc.mintTint, ink: cc.brandGreen),
                          label: l10n.logout,
                          onTap: () => _logout(context, ref),
                        ),
                        _Row(
                          icon: Icons.delete_outline,
                          tint: (
                            tint: Theme.of(context).colorScheme.errorContainer,
                            ink: Theme.of(context).colorScheme.error,
                          ),
                          label: l10n.deleteAccount,
                          danger: true,
                          onTap: () => context.push(Routes.deleteAccount),
                        ),
                      ],
                    ),
                    const SizedBox(height: CustomerShape.sectionGap),
                    Center(
                      child: Text(
                        l10n.appVersion(version),
                        style: Theme.of(context).textTheme.bodySmall
                            ?.copyWith(color: cc.inkMuted),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          AsyncError(:final error) => ErrorRetryView(
            error: error,
            onRetry: () => ref.read(currentUserProvider.notifier).reload(),
          ),
          _ => const SkeletonList(rows: 4),
        },
      ),
    );
  }
}

/// Account's policy rows: label, CMS slug, icon.
List<(String, String, IconData)> _policyRows(AppLocalizations l10n) => [
  (l10n.termsOfService, CmsSlugs.terms, Icons.description_outlined),
  (l10n.privacyPolicy, CmsSlugs.privacy, Icons.privacy_tip_outlined),
  (l10n.refundPolicy, CmsSlugs.refund, Icons.currency_rupee),
  (l10n.deliveryPolicy, CmsSlugs.deliveryPolicy, Icons.local_shipping_outlined),
  (l10n.contactUs, CmsSlugs.contact, Icons.contact_mail_outlined),
  (
    l10n.deleteAccountPolicyLink,
    CmsSlugs.deleteAccount,
    Icons.manage_accounts_outlined,
  ),
];

String _initials(String name) {
  final parts = name.trim().split(RegExp(r'\s+')).where((p) => p.isNotEmpty);
  if (parts.isEmpty) return '?';
  final first = parts.first.characters.first;
  final last = parts.length > 1 ? parts.last.characters.first : '';
  return (first + last).toUpperCase();
}

/// Keeps the country code and the last three digits.
String _maskPhone(String phone) {
  if (phone.length < 8) return phone;
  final tail = phone.substring(phone.length - 3);
  return '${phone.substring(0, 3)} ${'•' * (phone.length - 6)}$tail';
}

/// Name, mobile number and email with its state, Edit, and the ways to
/// add what is missing (`03 §2.11`): a phone (SMS OTP), an email or its
/// verification (email OTP).
class _ProfileHeader extends StatelessWidget {
  const _ProfileHeader({required this.user});

  final UserProfile user;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final cc = context.customerColors;
    final text = Theme.of(context).textTheme;
    final name = user.name;
    final hasPhone = user.hasPhone && user.phone.isNotEmpty;
    final email = user.email;
    const onDeep = Colors.white;
    final onDeepMuted = Colors.white.withValues(alpha: 0.82);
    Widget chip(Key key, IconData icon, String label, VoidCallback onPressed) =>
        ActionChip(
          key: key,
          avatar: Icon(icon, size: 16, color: cc.onYellow),
          label: Text(label),
          labelStyle: TextStyle(
            color: cc.onYellow,
            fontWeight: FontWeight.w700,
            fontFamily: customerFontFamily,
          ),
          backgroundColor: cc.yellow,
          side: BorderSide.none,
          shape: const StadiumBorder(),
          materialTapTargetSize: MaterialTapTargetSize.padded,
          onPressed: onPressed,
        );
    final muted = text.bodyMedium?.copyWith(color: onDeepMuted);
    // Home v3: the profile sits in a deep-green header area.
    return Container(
      padding: const EdgeInsets.fromLTRB(
        CustomerShape.screenPadding,
        JivoSpacing.sm,
        CustomerShape.screenPadding,
        CustomerShape.sectionGap,
      ),
      decoration: BoxDecoration(
        color: cc.deepGreen,
        borderRadius: const BorderRadius.vertical(
          bottom: Radius.circular(CustomerShape.cardRadius + 6),
        ),
      ),
      child: Row(
        children: [
          ExcludeSemantics(
            child: CircleAvatar(
              radius: 32,
              backgroundColor: cc.yellow,
              child: Text(
                _initials(name),
                style: text.titleLarge?.copyWith(
                  color: cc.onYellow,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ),
          const SizedBox(width: JivoSpacing.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  name,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: text.titleLarge?.copyWith(
                    color: onDeep,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  hasPhone ? _maskPhone(user.phone) : l10n.accountNoPhone,
                  key: const Key('account-phone'),
                  style: muted,
                ),
                if (email != null)
                  Row(
                    key: const Key('account-email'),
                    children: [
                      Flexible(
                        child: Text(
                          email,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: muted,
                        ),
                      ),
                      if (user.emailVerified) ...[
                        const SizedBox(width: JivoSpacing.xs),
                        Icon(
                          Icons.verified,
                          size: 16,
                          color: cc.yellow,
                          semanticLabel: l10n.accountEmailVerified,
                        ),
                      ],
                    ],
                  ),
                const SizedBox(height: JivoSpacing.sm),
                Wrap(
                  spacing: JivoSpacing.sm,
                  children: [
                    chip(
                      const Key('account-edit'),
                      Icons.edit_outlined,
                      l10n.edit,
                      () => context.push(Routes.editProfile),
                    ),
                    if (!hasPhone)
                      chip(
                        const Key('account-add-phone'),
                        Icons.phone_android,
                        l10n.addPhone,
                        () => context.push(Routes.addPhone),
                      ),
                    if (email == null)
                      chip(
                        const Key('account-add-email'),
                        Icons.mail_outline,
                        l10n.addEmail,
                        () => context.push(Routes.addEmail),
                      )
                    else if (!user.emailVerified)
                      chip(
                        const Key('account-verify-email'),
                        Icons.mark_email_read_outlined,
                        l10n.verifyEmailAction,
                        () => context.push(Routes.addEmail, extra: email),
                      ),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// A white card with a tinted icon well (Home's quick actions).
class _QuickTile extends StatelessWidget {
  const _QuickTile({
    required this.icon,
    required this.tint,
    required this.color,
    required this.label,
    required this.onTap,
    super.key,
  });

  final IconData icon;
  final Color tint;
  final Color color;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    return AccountCard(
      onTap: onTap,
      padding: const EdgeInsets.all(14),
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 44),
        child: Row(
          children: [
            IconWell(icon: icon, tint: tint, color: color, size: 44),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                label,
                style: Theme.of(context).textTheme.titleSmall
                    ?.copyWith(color: cc.ink),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Yellow card that opens Refer & earn (Home's refer accent). The amount
/// comes from the referral data; without it the text is generic.
class _ReferralStrip extends ConsumerWidget {
  const _ReferralStrip();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final cc = context.customerColors;
    final info = ref.watch(currentReferralProvider).value;
    // "1 free carton" or "₹90" (ADR 0002): never a ₹ amount for a carton.
    final active =
        info != null &&
        info.isEnabled &&
        referralRewardLabel(l10n, info) != null;
    final ink = cc.onYellow;
    return AccountCard(
      key: const Key('account-referral'),
      color: cc.yellow,
      onTap: () => context.push(Routes.referral),
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: 44),
        child: Row(
          children: [
            IconWell(
              icon: Icons.card_giftcard,
              tint: Colors.white.withValues(alpha: 0.6),
              color: ink,
              size: 44,
            ),
            const SizedBox(width: JivoSpacing.md),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    active
                        ? referralHeadlineText(l10n, info)
                        : l10n.referralStripGeneric,
                    style: Theme.of(context).textTheme.titleSmall
                        ?.copyWith(color: ink, fontWeight: FontWeight.w800),
                  ),
                  if (active && info.canApplyCode)
                    Text(
                      l10n.referralEntryHaveCode,
                      key: const Key('referral-have-code'),
                      style: TextStyle(color: ink),
                    ),
                ],
              ),
            ),
            Icon(Icons.chevron_right, color: ink),
          ],
        ),
      ),
    );
  }
}

class _Group extends StatelessWidget {
  const _Group({required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    return AccountCard(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Column(
        children: [
          for (var i = 0; i < children.length; i++) ...[
            if (i > 0)
              Divider(
                height: 1,
                indent: 72,
                endIndent: 16,
                color: cc.pageBackground,
              ),
            children[i],
          ],
        ],
      ),
    );
  }
}

class _Row extends StatelessWidget {
  const _Row({
    required this.icon,
    required this.tint,
    required this.label,
    required this.onTap,
    this.trailing,
    this.danger = false,
    super.key,
  });

  final IconData icon;
  final AccountTint tint;
  final String label;
  final VoidCallback onTap;
  final Widget? trailing;
  final bool danger;

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    final error = Theme.of(context).colorScheme.error;
    return ListTile(
      minTileHeight: 56,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16),
      leading: IconWell(icon: icon, tint: tint.tint, color: tint.ink),
      title: Text(
        label,
        style: Theme.of(context).textTheme.bodyLarge?.copyWith(
          color: danger ? error : cc.ink,
          fontWeight: FontWeight.w600,
        ),
      ),
      trailing: trailing ?? Icon(Icons.chevron_right, color: cc.inkSecondary),
      onTap: onTap,
    );
  }
}

/// Edit name and email; the phone is shown but not editable (`03 §2.11`).
class EditProfileScreen extends ConsumerWidget {
  const EditProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final user = ref.watch(currentUserProvider);
    return AccountPageTheme(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.editProfile)),
        body: switch (user) {
          AsyncData(:final value) => SingleChildScrollView(
            padding: const EdgeInsets.all(CustomerShape.screenPadding),
            child: AccountCard(
              padding: const EdgeInsets.all(CustomerShape.screenPadding),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (value.hasPhone && value.phone.isNotEmpty) ...[
                    TextFormField(
                      initialValue: value.phone,
                      enabled: false,
                      decoration: InputDecoration(
                        labelText: l10n.phoneLabel,
                        helperText: l10n.phoneNotEditable,
                      ),
                    ),
                    const SizedBox(height: JivoSpacing.lg),
                  ],
                  ProfileForm(
                    buttonLabel: l10n.save,
                    initialName: value.name,
                    initialEmail: value.email,
                    emailLocked: value.emailLocked,
                    onSaved: () {
                      showMessage(context, l10n.profileSaved);
                      context.pop();
                    },
                  ),
                ],
              ),
            ),
          ),
          AsyncError(:final error) => ErrorRetryView(
            error: error,
            onRetry: () => ref.read(currentUserProvider.notifier).reload(),
          ),
          _ => const SkeletonList(rows: 2),
        },
      ),
    );
  }
}

/// Delete account (`03 §2.2`): explain the 30-day grace period, confirm by
/// OTP, show when the data is anonymised, then sign out.
class DeleteAccountScreen extends ConsumerStatefulWidget {
  const DeleteAccountScreen({super.key});

  static const otpFieldKey = Key('delete-otp');

  @override
  ConsumerState<DeleteAccountScreen> createState() =>
      _DeleteAccountScreenState();
}

class _DeleteAccountScreenState extends ConsumerState<DeleteAccountScreen> {
  final _reason = TextEditingController();
  final _otp = TextEditingController();

  @override
  void dispose() {
    _reason.dispose();
    _otp.dispose();
    super.dispose();
  }

  String? _errorText(AppLocalizations l10n, Object? error) {
    if (error == null) return null;
    if (isApiError(error, ApiErrorCode.permissionDenied)) {
      return l10n.staffCannotDelete;
    }
    return describeErrorWithDetails(context, error);
  }

  Future<void> _confirm() async {
    final l10n = AppLocalizations.of(context);
    final controller = ref.read(deleteAccountProvider.notifier);
    final deletion = await controller.confirm(
      otp: _otp.text.trim(),
      reason: _reason.text,
    );
    if (deletion == null || !mounted) return;
    // Show the result first; signing out moves the router to login.
    await showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (context) => AlertDialog(
        title: Text(l10n.accountDeletedTitle),
        content: Text(
          l10n.accountDeletedBody(formatDate(deletion.anonymiseAfter)),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: Text(l10n.ok),
          ),
        ],
      ),
    );
    await controller.finish();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(deleteAccountProvider);
    final user = ref.watch(launchStateProvider).user;
    // A verified email confirms by email (06: a `delete_account` OTP to
    // it), even when the account also has a phone: SMS may not deliver.
    // The phone is used otherwise.
    final phone = user?.phone ?? '';
    final byEmail = (user?.email?.isNotEmpty ?? false) && user!.emailVerified;
    final destination = byEmail ? user.email! : phone;

    return AccountPageTheme(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.deleteAccountTitle)),
        body: SingleChildScrollView(
          padding: const EdgeInsets.all(CustomerShape.screenPadding),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(l10n.deleteAccountExplainer),
              Align(
                alignment: AlignmentDirectional.centerStart,
                child: TextButton(
                  key: const Key('delete-account-policy'),
                  onPressed: () =>
                      openPolicyPage(context, ref, CmsSlugs.deleteAccount),
                  child: Text(l10n.deleteAccountPolicyLink),
                ),
              ),
              const SizedBox(height: JivoSpacing.sm),
              TextField(
                controller: _reason,
                maxLines: 3,
                maxLength: 500,
                enabled: state.step == DeleteStep.explain,
                decoration: InputDecoration(labelText: l10n.deleteReasonLabel),
              ),
              const SizedBox(height: JivoSpacing.lg),
              if (state.step == DeleteStep.explain) ...[
                if (state.error != null)
                  Text(
                    _errorText(l10n, state.error)!,
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.error,
                    ),
                  ),
                const SizedBox(height: JivoSpacing.md),
                BusyButton(
                  label: l10n.sendOtpToConfirm,
                  busy: state.busy,
                  onPressed: destination.isEmpty
                      ? null
                      : () => ref
                            .read(deleteAccountProvider.notifier)
                            .sendOtp(
                              destination,
                              method: byEmail
                                  ? LoginMethod.email
                                  : LoginMethod.phone,
                            ),
                ),
              ] else ...[
                Text(l10n.deleteOtpSentTo(destination)),
                const SizedBox(height: JivoSpacing.md),
                TextField(
                  key: DeleteAccountScreen.otpFieldKey,
                  controller: _otp,
                  keyboardType: TextInputType.number,
                  autofillHints: const [AutofillHints.oneTimeCode],
                  inputFormatters: [
                    FilteringTextInputFormatter.digitsOnly,
                    LengthLimitingTextInputFormatter(
                      state.challenge?.otpLength ?? 6,
                    ),
                  ],
                  decoration: InputDecoration(
                    labelText: l10n.otpLabel,
                    errorText: _errorText(l10n, state.error),
                    errorMaxLines: 3,
                  ),
                ),
                const SizedBox(height: JivoSpacing.xl),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    style: FilledButton.styleFrom(
                      backgroundColor: Theme.of(context).colorScheme.error,
                      foregroundColor: Theme.of(context).colorScheme.onError,
                    ),
                    onPressed: state.busy ? null : _confirm,
                    child: state.busy
                        ? const SizedBox.square(
                            dimension: 20,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : Text(l10n.deleteMyAccount),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
