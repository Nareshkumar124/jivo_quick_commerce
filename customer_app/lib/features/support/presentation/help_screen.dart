import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/launch_state.dart';
import '../../../app/providers.dart';
import '../../../app/redirect.dart';
import '../../../app/repositories.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/widgets/state_views.dart';
import '../../cms/data/cms_repository.dart';
import '../../cms/presentation/policy_links.dart';
import '../domain/support_models.dart';
import 'support_controllers.dart';
import '../../profile/presentation/account_style.dart';
import '../../../app/theme.dart';

/// Help & support (`03 §2.11`, screen #31; P7 API since T-713): call
/// or email support, "Get help with an order", my tickets and the FAQs.
/// Contact, delivery and refund policy pages are always listed. Where
/// [supportAvailableProvider] is false (tests) tickets and FAQs are hidden.
class HelpScreen extends ConsumerWidget {
  const HelpScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final available = ref.watch(supportAvailableProvider);
    final config = ref.watch(launchStateProvider).config;
    final phone = config?.supportPhone;
    final email = config?.supportEmail;

    final cc = context.customerColors;
    final tints = accountTints(cc);
    Widget well(IconData icon, int i) => IconWell(
      icon: icon,
      tint: tints[i % tints.length].tint,
      color: tints[i % tints.length].ink,
    );
    final chevron = Icon(Icons.chevron_right, color: cc.inkSecondary);
    final titleStyle = theme.textTheme.bodyLarge?.copyWith(
      color: cc.ink,
      fontWeight: FontWeight.w600,
    );

    return AccountPageTheme(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.helpTitle)),
        body: RefreshIndicator(
          onRefresh: () async => ref.invalidate(faqsProvider),
          child: ListView(
            key: const Key('help'),
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.only(
              top: JivoSpacing.sm,
              bottom: CustomerShape.sectionGap,
            ),
            children: [
              if (available)
                AccountGroup(
                  children: [
                    ListTile(
                      key: const Key('help-new-ticket'),
                      minTileHeight: 56,
                      leading: well(Icons.support_agent, 3),
                      title: Text(l10n.helpWithOrder, style: titleStyle),
                      subtitle: Text(l10n.helpWithOrderSubtitle),
                      trailing: chevron,
                      onTap: () => context.push(Routes.newTicket()),
                    ),
                    ListTile(
                      key: const Key('help-tickets'),
                      minTileHeight: 56,
                      leading: well(Icons.forum_outlined, 1),
                      title: Text(l10n.myTickets, style: titleStyle),
                      trailing: chevron,
                      onTap: () => context.push(Routes.tickets),
                    ),
                  ],
                ),
              if (phone != null || email != null) ...[
                const SizedBox(height: 12),
                AccountGroup(
                  children: [
                    if (phone != null)
                      ListTile(
                        key: const Key('help-call'),
                        minTileHeight: 56,
                        leading: well(Icons.call_outlined, 0),
                        title: Text(l10n.callSupport, style: titleStyle),
                        subtitle: Text(phone),
                        onTap: () => ref
                            .read(urlOpenerProvider)
                            .open(Uri(scheme: 'tel', path: phone)),
                      ),
                    if (email != null)
                      ListTile(
                        key: const Key('help-email'),
                        minTileHeight: 56,
                        leading: well(Icons.mail_outline, 4),
                        title: Text(l10n.emailSupport, style: titleStyle),
                        subtitle: Text(email),
                        onTap: () => ref
                            .read(urlOpenerProvider)
                            .open(Uri(scheme: 'mailto', path: email)),
                      ),
                  ],
                ),
              ],
              const SizedBox(height: 12),
              // The policy pages people look for from Help (Play Store
              // launch): contact details, delivery and refund rules.
              AccountGroup(
                children: [
                  for (final (i, (label, slug, icon)) in [
                    (
                      l10n.contactUs,
                      CmsSlugs.contact,
                      Icons.contact_mail_outlined,
                    ),
                    (
                      l10n.deliveryPolicy,
                      CmsSlugs.deliveryPolicy,
                      Icons.local_shipping_outlined,
                    ),
                    (l10n.refundPolicy, CmsSlugs.refund, Icons.currency_rupee),
                  ].indexed)
                    ListTile(
                      key: Key('help-page-$slug'),
                      minTileHeight: 56,
                      leading: well(icon, i + 1),
                      title: Text(label, style: titleStyle),
                      trailing: chevron,
                      onTap: () => openPolicyPage(context, ref, slug),
                    ),
                ],
              ),
              if (available) ...[
                AccountSectionTitle(l10n.faqTitle),
                const _FaqSection(),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _FaqSection extends ConsumerWidget {
  const _FaqSection();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    return switch (ref.watch(faqsProvider)) {
      AsyncData(:final value) when value.isEmpty => Padding(
        padding: const EdgeInsets.all(CustomerShape.screenPadding),
        child: Text(l10n.faqEmpty, key: const Key('faq-empty')),
      ),
      AsyncData(:final value) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final (category, faqs) in groupFaqs(value)) ...[
            Padding(
              padding: const EdgeInsets.fromLTRB(
                CustomerShape.screenPadding,
                JivoSpacing.sm,
                CustomerShape.screenPadding,
                JivoSpacing.sm,
              ),
              // A header for screen readers (CA-34).
              child: Semantics(
                header: true,
                child: Text(
                  category,
                  style: theme.textTheme.titleSmall?.copyWith(
                    color: cc.inkSecondary,
                  ),
                ),
              ),
            ),
            AccountGroup(
              children: [
                for (final faq in faqs)
                  ExpansionTile(
                    key: Key('faq-${faq.id}'),
                    title: Text(
                      faq.question,
                      style: theme.textTheme.bodyLarge?.copyWith(
                        color: cc.ink,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    shape: const Border(),
                    collapsedShape: const Border(),
                    iconColor: cc.brandGreen,
                    collapsedIconColor: cc.inkSecondary,
                    expandedCrossAxisAlignment: CrossAxisAlignment.start,
                    childrenPadding: const EdgeInsets.fromLTRB(
                      16,
                      0,
                      16,
                      JivoSpacing.md,
                    ),
                    children: [
                      Text(
                        faq.answer,
                        style: TextStyle(color: cc.inkSecondary),
                      ),
                    ],
                  ),
              ],
            ),
            const SizedBox(height: 12),
          ],
        ],
      ),
      AsyncError(:final error) => SizedBox(
        height: 280,
        child: ErrorRetryView(
          error: error,
          onRetry: () => ref.invalidate(faqsProvider),
        ),
      ),
      _ => const SizedBox(height: 240, child: SkeletonList(rows: 4)),
    };
  }
}

/// FAQs grouped by category, keeping the server's order.
List<(String, List<Faq>)> groupFaqs(List<Faq> faqs) {
  final groups = <String, List<Faq>>{};
  for (final faq in faqs) {
    groups.putIfAbsent(faq.category, () => []).add(faq);
  }
  return [for (final e in groups.entries) (e.key, e.value)];
}
