import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/providers.dart';
import '../../../app/routes.dart';
import '../../../app/theme.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/errors/rider_error_text.dart';
import '../../launch/presentation/launch_controller.dart';
import '../../legal/data/legal_repository.dart';
import '../domain/support_models.dart';
import 'support_email_button.dart';
import '../../profile/presentation/account_style.dart';
import 'support_providers.dart';

/// Help and support (04 §2.9, screen 20; P7): call or email support, raise a
/// ticket, my tickets, the rider FAQs and the legal pages.
class HelpScreen extends ConsumerWidget {
  const HelpScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final supportPhone = ref
        .watch(launchControllerProvider)
        .config
        ?.support
        .phone;
    final canCall = supportPhone != null && supportPhone.trim().isNotEmpty;
    final supportEmail = supportEmailOf(
      ref.watch(launchControllerProvider).config,
    );
    final faqs = ref.watch(faqsProvider);

    return AccountPageTheme(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.helpTitle)),
        body: RefreshIndicator(
          onRefresh: () async => ref.invalidate(faqsProvider),
          child: ListView(
            key: const Key('help-list'),
            padding: const EdgeInsets.all(AccountShape.padding),
            children: [
              // Contact card: raise a ticket (the one primary action), then
              // call or email support.
              AccountCard(
                padding: const EdgeInsets.all(AccountShape.padding),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        IconWell(
                          icon: Icons.support_agent,
                          tint: accountTints[0],
                          size: 52,
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Text(
                            l10n.helpTitle,
                            style: theme.textTheme.titleLarge?.copyWith(
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 16),
                    FilledButton.icon(
                      key: const Key('help-raise-ticket'),
                      style: FilledButton.styleFrom(
                        minimumSize: const Size.fromHeight(
                          AccountShape.primaryHeight,
                        ),
                      ),
                      onPressed: () => context.push(Routes.newTicket()),
                      icon: const Icon(Icons.edit_note),
                      label: Text(l10n.helpRaiseTicket),
                    ),
                    if (canCall) ...[
                      const SizedBox(height: 12),
                      OutlinedButton.icon(
                        key: const Key('help-call-support'),
                        style: OutlinedButton.styleFrom(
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
                    ],
                    if (supportEmail != null) ...[
                      const SizedBox(height: 12),
                      SupportEmailButton(
                        key: const Key('help-email-support'),
                        email: supportEmail,
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(height: 16),
              AccountGroup(
                children: [
                  AccountRow(
                    key: const Key('help-my-tickets'),
                    icon: Icons.forum_outlined,
                    tint: accountTints[1],
                    title: l10n.ticketsTitle,
                    onTap: () => context.push(Routes.tickets),
                  ),
                ],
              ),
              AccountSectionTitle(l10n.helpFaqTitle),
              switch (faqs) {
                AsyncData(:final value) when value.isEmpty => AccountCard(
                  child: Text(
                    l10n.helpFaqEmpty,
                    key: const Key('help-faq-empty'),
                    style: theme.textTheme.bodyLarge?.copyWith(
                      color: AccountColors.inkSecondary,
                    ),
                  ),
                ),
                AsyncData(:final value) => _FaqList(faqs: value),
                AsyncError(:final error) => AccountCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        riderApiErrorMessage(context, ApiError.from(error)),
                        key: const Key('help-faq-error'),
                        style: theme.textTheme.bodyLarge,
                      ),
                      const SizedBox(height: 12),
                      OutlinedButton(
                        key: const Key('help-faq-retry'),
                        style: OutlinedButton.styleFrom(
                          minimumSize: const Size.fromHeight(48),
                        ),
                        onPressed: () => ref.invalidate(faqsProvider),
                        child: Text(l10n.retry),
                      ),
                    ],
                  ),
                ),
                _ => const Padding(
                  padding: EdgeInsets.all(16),
                  child: Center(child: CircularProgressIndicator()),
                ),
              },
              AccountSectionTitle(l10n.legalTitle),
              AccountGroup(
                children: [
                  for (final (i, page) in LegalSlug.values.indexed)
                    AccountRow(
                      key: Key('help-legal-${page.slug}'),
                      icon: switch (page) {
                        LegalSlug.riderAgreement => Icons.description_outlined,
                        LegalSlug.privacy => Icons.privacy_tip_outlined,
                        LegalSlug.locationDisclosure =>
                          Icons.location_on_outlined,
                      },
                      tint: accountTints[(i + 2) % accountTints.length],
                      title: legalPageName(l10n, page),
                      onTap: () => context.push(Routes.legal(page.slug)),
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

String legalPageName(AppLocalizations l10n, LegalSlug page) => switch (page) {
  LegalSlug.riderAgreement => l10n.legalRiderAgreement,
  LegalSlug.privacy => l10n.legalPrivacy,
  LegalSlug.locationDisclosure => l10n.legalLocationDisclosure,
};

class _FaqList extends StatelessWidget {
  const _FaqList({required this.faqs});

  final List<Faq> faqs;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final groups = groupFaqs(faqs).toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (g, group) in groups.indexed) ...[
          Padding(
            padding: EdgeInsets.only(top: g == 0 ? 0 : 16, bottom: 8, left: 4),
            child: AccountPill(
              label: group.category,
              tint: accountTints[g % accountTints.length],
            ),
          ),
          AccountCard(
            padding: const EdgeInsets.symmetric(vertical: 4),
            child: Column(
              children: [
                for (final (i, faq) in group.entries.indexed) ...[
                  if (i > 0)
                    const Divider(
                      height: 1,
                      indent: 16,
                      endIndent: 16,
                      color: AccountColors.page,
                    ),
                  ExpansionTile(
                    key: Key('faq-${faq.id}'),
                    minTileHeight: kRiderListRowMin,
                    title: Text(
                      faq.question,
                      style: theme.textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                    expandedCrossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        faq.answer,
                        style: theme.textTheme.bodyLarge?.copyWith(
                          color: AccountColors.inkSecondary,
                        ),
                      ),
                    ],
                  ),
                ],
              ],
            ),
          ),
        ],
      ],
    );
  }
}
