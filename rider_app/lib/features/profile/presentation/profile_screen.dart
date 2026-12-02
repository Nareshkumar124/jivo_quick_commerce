import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_api/jivo_api.dart' show RiderStatusEnum;
import 'package:jivo_core/jivo_core.dart';

import '../../../app/env.dart';
import '../../../app/providers.dart';
import '../../../app/routes.dart';
import '../../../l10n/app_localizations.dart';

import 'package:jivo_core/helpers.dart';

import '../../auth/domain/rider_account.dart';
import '../../auth/presentation/logout_button.dart';
import '../../auth/presentation/rider_account_controller.dart';
import '../../launch/presentation/launch_controller.dart';
import '../../legal/presentation/account_menu_button.dart';
import '../../onboarding/data/fake_rider_onboarding_backend.dart';
import '../../onboarding/domain/kyc_document.dart';
import '../../onboarding/domain/rider_profile.dart';
import '../../onboarding/presentation/onboarding_providers.dart';
import '../../onboarding/domain/validators.dart';
import '../../onboarding/presentation/onboarding_text.dart';
import '../../support/presentation/support_email_button.dart';
import 'account_style.dart';

/// Profile (04 §2.9, screen 18): photo, name, phone, home store, vehicle,
/// KYC status and rating, from `GET /rider/me/`; the documents (re-upload
/// of rejected ones), call or email support and log out.
class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final profile = ref.watch(riderProfileControllerProvider);
    final value = profile.value;
    final Widget body;
    if (value != null) {
      body = _ProfileBody(profile: value);
    } else if (profile.hasError) {
      body = Center(
        child: Padding(
          padding: const EdgeInsets.all(AccountShape.sectionGap),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const IconWell(
                icon: Icons.cloud_off,
                tint: accountDangerTint,
                size: 64,
              ),
              const SizedBox(height: 16),
              Text(
                onboardingErrorText(context, ApiError.from(profile.error!)),
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.bodyLarge,
              ),
              const SizedBox(height: AccountShape.sectionGap),
              FilledButton(
                key: const Key('profile-retry'),
                style: FilledButton.styleFrom(
                  minimumSize: const Size(160, AccountShape.primaryHeight),
                ),
                onPressed: () =>
                    ref.read(riderProfileControllerProvider.notifier).reload(),
                child: Text(l10n.retry),
              ),
            ],
          ),
        ),
      );
    } else {
      body = const Center(child: CircularProgressIndicator());
    }
    return AccountPageTheme(
      child: Scaffold(
        appBar: AppBar(
          title: Text(l10n.profileTitle),
          backgroundColor: AccountColors.deepGreen,
          foregroundColor: Colors.white,
          iconTheme: const IconThemeData(color: Colors.white),
          actionsIconTheme: const IconThemeData(color: Colors.white),
          titleTextStyle: Theme.of(context).textTheme.titleLarge
              ?.copyWith(color: Colors.white, fontWeight: FontWeight.w800),
          systemOverlayStyle: accountOnDeepUiStyle,
        ),
        body: body,
      ),
    );
  }
}

class _ProfileBody extends ConsumerWidget {
  const _ProfileBody({required this.profile});

  final RiderProfile profile;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final account = ref.watch(riderAccountControllerProvider);
    final loginPhone = account is AccountLoaded ? account.user.phone : null;
    // `phone` of `GET /rider/me/`: the login phone, or `contact_phone` for
    // an email sign-up, which the rider can change here.
    final phone = profile.phone ?? loginPhone;
    final emailAccount = account is AccountLoaded && !account.user.hasPhone;
    final store = profile.homeStore ?? profile.preferredStore;
    final photo = profile.photoUrl;
    final safePhoto = Uri.tryParse(photo ?? '')?.scheme == 'https';
    final vehicle = [
      vehicleName(l10n, profile.vehicleType),
      ?profile.vehicleNumber,
    ].join(' · ');
    // Missing or rejected documents: the rider uploads them again from the
    // documents screen.
    final attention =
        profile.missingDocuments.length + profile.rejectedDocuments.length;
    final inReview = profile.documents.any(
      (d) => d.status == DocumentReviewStatus.pending,
    );
    final supportPhone = ref
        .watch(launchControllerProvider)
        .config
        ?.support
        .phone;
    final canCallSupport =
        supportPhone != null && supportPhone.trim().isNotEmpty;
    final supportEmail = supportEmailOf(
      ref.watch(launchControllerProvider).config,
    );
    final policies = policyUris(ref);
    final devReview =
        ref.watch(appEnvProvider).showDevTools &&
        ref.watch(riderOnboardingRepositoryProvider)
            is FakeRiderOnboardingBackend;
    const onDeepMuted = Color(0xD9FFFFFF);
    const gap = SizedBox(height: AccountShape.sectionGap);
    const openIcon = Icon(
      Icons.open_in_new,
      size: 20,
      color: AccountColors.inkSecondary,
    );

    return RefreshIndicator(
      onRefresh: ref.read(riderProfileControllerProvider.notifier).reload,
      child: ListView(
        key: const Key('profile-list'),
        padding: const EdgeInsets.only(bottom: AccountShape.sectionGap),
        children: [
          // The deep-green header: photo, name, phone and KYC state.
          Container(
            padding: const EdgeInsets.fromLTRB(
              AccountShape.padding,
              8,
              AccountShape.padding,
              AccountShape.sectionGap,
            ),
            decoration: const BoxDecoration(
              color: AccountColors.deepGreen,
              borderRadius: BorderRadius.vertical(
                bottom: Radius.circular(AccountShape.cardRadius + 6),
              ),
            ),
            child: Row(
              children: [
                CircleAvatar(
                  key: const Key('profile-photo'),
                  radius: 40,
                  backgroundColor: AccountColors.yellow,
                  // Only an https URL (a short-lived signed URL from the
                  // private bucket) is loaded.
                  foregroundImage: safePhoto ? NetworkImage(photo!) : null,
                  onForegroundImageError: safePhoto ? (_, _) {} : null,
                  child: const Icon(
                    Icons.person,
                    size: 44,
                    color: AccountColors.onYellow,
                  ),
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        profile.fullName,
                        key: const Key('profile-name'),
                        style: theme.textTheme.headlineSmall?.copyWith(
                          color: Colors.white,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      if (phone != null && !emailAccount) ...[
                        const SizedBox(height: 2),
                        Text(
                          IndianMobile.format(phone),
                          key: const Key('profile-phone'),
                          style: theme.textTheme.bodyLarge?.copyWith(
                            color: onDeepMuted,
                          ),
                        ),
                      ],
                      const SizedBox(height: 10),
                      AccountPill(
                        label: _kycText(l10n, profile.status),
                        icon: profile.status == RiderStatusEnum.ACTIVE
                            ? Icons.verified
                            : Icons.hourglass_top,
                        tint: (
                          tint: AccountColors.yellow,
                          ink: AccountColors.onYellow,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          gap,
          Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: AccountShape.padding,
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (emailAccount) ...[
                  AccountGroup(
                    children: [
                      _InfoRow(
                        key: const Key('profile-contact-phone'),
                        icon: Icons.phone,
                        tint: accountTints[1],
                        label: l10n.profileMobile,
                        value: profile.contactPhone == null
                            ? l10n.profileMobileAdd
                            : IndianMobile.format(profile.contactPhone!),
                        trailingIcon: Icons.edit,
                        onTap: () => showDialog<void>(
                          context: context,
                          builder: (_) => _ContactPhoneDialog(
                            initial: profile.contactPhone,
                          ),
                        ),
                      ),
                    ],
                  ),
                  gap,
                ],
                AccountGroup(
                  children: [
                    _InfoRow(
                      key: const Key('profile-store'),
                      icon: Icons.store,
                      tint: accountTints[0],
                      label: l10n.profileHomeStore,
                      value: l10n.registerStoreOption(store.name, store.city),
                    ),
                    _InfoRow(
                      key: const Key('profile-vehicle'),
                      icon: Icons.two_wheeler,
                      tint: accountTints[1],
                      label: l10n.profileVehicle,
                      value: vehicle,
                    ),
                    _InfoRow(
                      key: const Key('profile-kyc'),
                      icon: Icons.verified_user,
                      tint: accountTints[4],
                      label: l10n.profileKycStatus,
                      value: _kycText(l10n, profile.status),
                    ),
                    _InfoRow(
                      key: const Key('profile-rating'),
                      icon: Icons.star,
                      tint: accountTints[2],
                      label: l10n.profileRating,
                      value: profile.rating == null
                          ? l10n.profileNoRating
                          : l10n.profileRatingValue(profile.rating!),
                      onTap: () => context.push(Routes.rating),
                    ),
                    if (profile.bankAccount case final bank?)
                      _InfoRow(
                        key: const Key('profile-bank'),
                        icon: Icons.account_balance,
                        tint: accountTints[3],
                        label: l10n.bankTitle,
                        value: l10n.bankSaved(
                          bank.accountNumberMasked,
                          bank.ifsc,
                        ),
                      ),
                  ],
                ),
                gap,
                AccountGroup(
                  children: [
                    AccountRow(
                      key: const Key('profile-documents'),
                      icon: attention > 0
                          ? Icons.error_outline
                          : Icons.badge_outlined,
                      tint: attention > 0 ? accountDangerTint : accountTints[0],
                      title: l10n.documentsTitle,
                      subtitle: attention > 0
                          ? l10n.profileDocumentsAttention(attention)
                          : inReview
                          ? l10n.profileDocumentsInReview
                          : l10n.profileDocumentsAllGood,
                      subtitleKey: const Key('profile-documents-status'),
                      subtitleStyle: attention > 0
                          ? theme.textTheme.bodyMedium?.copyWith(
                              color: AccountColors.danger,
                              fontWeight: FontWeight.w700,
                            )
                          : null,
                      onTap: () => context.push(Routes.profileDocuments),
                    ),
                    AccountRow(
                      key: const Key('profile-help'),
                      icon: Icons.support_agent,
                      tint: accountTints[3],
                      title: l10n.helpTitle,
                      subtitle: l10n.helpProfileSubtitle,
                      onTap: () => context.push(Routes.help),
                    ),
                  ],
                ),
                if (devReview && attention == 0)
                  Padding(
                    padding: const EdgeInsets.only(top: 12),
                    child: OutlinedButton(
                      key: const Key('dev-reject-document'),
                      onPressed: () {
                        (ref.read(
                          riderOnboardingRepositoryProvider,
                        ) as FakeRiderOnboardingBackend).rejectDocument(
                          profile.requiredDocuments.contains(
                                KycDocumentType.drivingLicence,
                              )
                              ? KycDocumentType.drivingLicence
                              : KycDocumentType.pan,
                        );
                        ref
                            .read(riderProfileControllerProvider.notifier)
                            .reload();
                      },
                      child: Text(l10n.devRejectDocument),
                    ),
                  ),
                if (canCallSupport) ...[
                  gap,
                  AccountCard(
                    padding: const EdgeInsets.all(AccountShape.padding),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Row(
                          children: [
                            IconWell(
                              icon: Icons.headset_mic,
                              tint: accountTints[4],
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Text(
                                l10n.profileSupport,
                                style: theme.textTheme.titleMedium?.copyWith(
                                  fontWeight: FontWeight.w800,
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 8),
                        Text(
                          l10n.profileSupportBody,
                          style: theme.textTheme.bodyMedium?.copyWith(
                            color: AccountColors.inkSecondary,
                          ),
                        ),
                        const SizedBox(height: 16),
                        FilledButton.icon(
                          key: const Key('profile-call-support'),
                          style: FilledButton.styleFrom(
                            minimumSize: const Size.fromHeight(
                              AccountShape.primaryHeight,
                            ),
                          ),
                          onPressed: () => ref
                              .read(urlOpenerProvider)
                              .open(Uri(scheme: 'tel', path: supportPhone)),
                          icon: const Icon(Icons.call),
                          label: Text(l10n.callSupport),
                        ),
                        if (supportEmail != null) ...[
                          const SizedBox(height: 12),
                          SupportEmailButton(
                            key: const Key('profile-email-support'),
                            email: supportEmail,
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
                gap,
                // Google Play: the policies and account deletion are
                // reachable after login.
                AccountGroup(
                  children: [
                    AccountRow(
                      key: const Key('profile-terms'),
                      icon: Icons.description_outlined,
                      tint: accountTints[1],
                      title: l10n.policyTermsOfUse,
                      trailing: openIcon,
                      enabled: policies.terms != null,
                      onTap: () =>
                          ref.read(urlOpenerProvider).open(policies.terms!),
                    ),
                    AccountRow(
                      key: const Key('profile-privacy'),
                      icon: Icons.privacy_tip_outlined,
                      tint: accountTints[4],
                      title: l10n.policyPrivacy,
                      trailing: openIcon,
                      enabled: policies.privacy != null,
                      onTap: () =>
                          ref.read(urlOpenerProvider).open(policies.privacy!),
                    ),
                  ],
                ),
                gap,
                AccountGroup(
                  children: [
                    AccountRow(
                      key: const Key('profile-logout'),
                      icon: Icons.logout,
                      tint: accountTints[0],
                      title: l10n.logout,
                      trailing: null,
                      onTap: () => logoutWithFeedback(context, ref),
                    ),
                    AccountRow(
                      key: const Key('profile-delete-account'),
                      icon: Icons.delete_forever_outlined,
                      tint: accountDangerTint,
                      title: l10n.deleteAccountTitle,
                      titleColor: AccountColors.danger,
                      subtitle: l10n.deleteAccountEntrySubtitle,
                      onTap: () => context.push(Routes.deleteAccount),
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

  static String _kycText(AppLocalizations l10n, RiderStatusEnum status) =>
      switch (status) {
        RiderStatusEnum.ACTIVE => l10n.profileKycApproved,
        RiderStatusEnum.PENDING_KYC => l10n.docStatusPending,
        RiderStatusEnum.REJECTED => l10n.statusRejectedTitle,
        RiderStatusEnum.SUSPENDED => l10n.statusSuspendedTitle,
        _ => l10n.statusUnknownTitle,
      };
}

class _InfoRow extends StatelessWidget {
  const _InfoRow({
    required this.icon,
    required this.tint,
    required this.label,
    required this.value,
    this.onTap,
    this.trailingIcon = Icons.chevron_right,
    super.key,
  });

  final IconData icon;
  final AccountTint tint;
  final String label;
  final String value;
  final VoidCallback? onTap;
  final IconData trailingIcon;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return InkWell(
      onTap: onTap,
      child: ConstrainedBox(
        constraints: const BoxConstraints(minHeight: AccountShape.rowMinHeight),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
          child: Row(
            children: [
              IconWell(icon: icon, tint: tint),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      label,
                      style: text.bodySmall?.copyWith(
                        color: AccountColors.inkSecondary,
                      ),
                    ),
                    Text(
                      value,
                      style: text.titleMedium?.copyWith(
                        color: AccountColors.ink,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
              ),
              if (onTap != null)
                Icon(trailingIcon, color: AccountColors.inkSecondary),
            ],
          ),
        ),
      ),
    );
  }
}

/// Change `contact_phone` (email accounts): 10 digits, checked here for
/// shape; the server decides the rest (`VALIDATION_ERROR` on it).
class _ContactPhoneDialog extends ConsumerStatefulWidget {
  const _ContactPhoneDialog({required this.initial});

  final String? initial;

  @override
  ConsumerState<_ContactPhoneDialog> createState() =>
      _ContactPhoneDialogState();
}

class _ContactPhoneDialogState extends ConsumerState<_ContactPhoneDialog> {
  late final _controller = TextEditingController(
    text: IndianMobile.nationalDigits(widget.initial ?? ''),
  );
  String? _error;
  bool _saving = false;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final l10n = AppLocalizations.of(context);
    final invalid = validateContactPhone(_controller.text);
    if (invalid != null) {
      setState(() => _error = fieldErrorText(l10n, invalid));
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    final error = await ref
        .read(riderProfileControllerProvider.notifier)
        .updateContactPhone(IndianMobile.toE164(_controller.text)!);
    if (!mounted) return;
    if (error == null) {
      final messenger = ScaffoldMessenger.of(context);
      Navigator.of(context).pop();
      messenger.showSnackBar(SnackBar(content: Text(l10n.profileMobileSaved)));
      return;
    }
    setState(() {
      _saving = false;
      _error = error.code == ApiErrorCode.validationError
          ? l10n.profileMobileServerInvalid
          : onboardingErrorText(context, error);
    });
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    return AlertDialog(
      title: Text(l10n.profileMobileEdit),
      content: TextField(
        key: const Key('profile-contact-phone-field'),
        controller: _controller,
        autofocus: true,
        keyboardType: TextInputType.phone,
        inputFormatters: [
          FilteringTextInputFormatter.digitsOnly,
          LengthLimitingTextInputFormatter(10),
        ],
        decoration: InputDecoration(
          labelText: l10n.profileMobile,
          hintText: l10n.loginPhoneHint,
          prefixText: '+91 ',
          errorText: _error,
          errorMaxLines: 3,
        ),
        onChanged: (_) {
          if (_error != null) setState(() => _error = null);
        },
        onSubmitted: (_) => _saving ? null : _save(),
      ),
      actions: [
        TextButton(
          onPressed: _saving ? null : () => Navigator.of(context).pop(),
          child: Text(l10n.profileMobileCancel),
        ),
        FilledButton(
          key: const Key('profile-contact-phone-save'),
          style: FilledButton.styleFrom(minimumSize: const Size(96, 56)),
          onPressed: _saving ? null : _save,
          child: _saving
              ? const SizedBox.square(
                  dimension: 24,
                  child: CircularProgressIndicator(strokeWidth: 3),
                )
              : Text(l10n.profileMobileSave),
        ),
      ],
    );
  }
}
