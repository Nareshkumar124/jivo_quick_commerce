import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../app/routes.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/format/ist_format.dart';
import '../../../shared/widgets/paged_list_view.dart';
import '../domain/inbox.dart';
import 'inbox_providers.dart';
import '../../profile/presentation/account_style.dart';
import 'rider_links.dart';

/// The in-app inbox (04 §2.10): newest first, unread in bold with a dot. A
/// tap marks the entry read and opens its `jivo://rider/...` link, if any
/// ([routeForRiderLink]); "Mark all read" clears the badge.
class InboxScreen extends ConsumerWidget {
  const InboxScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(inboxControllerProvider);
    final notifier = ref.read(inboxControllerProvider.notifier);
    final anyUnread = state.items.any((e) => !e.read);
    return AccountPageTheme(
      child: Scaffold(
        appBar: AppBar(
          title: Text(l10n.inboxTitle),
          actions: [
            if (anyUnread)
              // An icon (48 dp) rather than words: at 200 % text the words
              // pushed the app bar past the screen edge.
              IconButton(
                key: const Key('inbox-mark-all'),
                tooltip: l10n.inboxMarkAllRead,
                constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                icon: const Icon(Icons.done_all),
                onPressed: () async {
                  final messenger = ScaffoldMessenger.of(context);
                  if (!await notifier.markAllRead()) {
                    messenger.showSnackBar(
                      SnackBar(content: Text(l10n.inboxMarkAllFailed)),
                    );
                  }
                },
              ),
          ],
        ),
        body: PagedListView(
          state: state,
          onRefresh: notifier.refresh,
          onLoadMore: notifier.loadMore,
          emptyText: l10n.inboxEmpty,
          emptyIcon: Icons.notifications_none,
          itemBuilder: (context, entry) => _InboxTile(
            entry: entry,
            onTap: () {
              unawaited(notifier.markRead(entry.id));
              if (routeForRiderLink(entry.link) case final route?) {
                ref.read(riderLinkNavigatorProvider)(route);
              }
            },
          ),
        ),
      ),
    );
  }
}

/// The icon of an inbox `category` (`InboxNotificationCategoryEnum`:
/// order, promo, system, support). UX audit RA-23: rider wording, so an
/// order update is the rider's task, support is a ticket reply and system
/// is about the rider's account. Unknown values fall back to `info`.
IconData inboxIconOf(String category) => switch (category) {
  'order' => Icons.two_wheeler,
  'support' => Icons.forum,
  'system' => Icons.badge,
  'promo' => Icons.campaign,
  _ => Icons.info_outline,
};

class _InboxTile extends StatelessWidget {
  const _InboxTile({required this.entry, required this.onTap});

  final InboxEntry entry;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final unread = !entry.read;
    final tint = _inboxTintOf(entry.category);
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: AccountCard(
        key: Key('inbox-${entry.id}'),
        onTap: onTap,
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            ExcludeSemantics(
              child: Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  color: tint.tint,
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Icon(
                  inboxIconOf(entry.category),
                  key: Key('inbox-${entry.id}-icon'),
                  size: 24,
                  color: tint.ink,
                ),
              ),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    entry.title,
                    key: Key('inbox-${entry.id}-title'),
                    // RA-23: TalkBack hears which entries are unread, not
                    // only sighted riders (bold title and dot).
                    semanticsLabel: unread
                        ? AppLocalizations.of(context)
                              .inboxUnreadEntry(entry.title)
                        : null,
                    style: theme.textTheme.titleMedium?.copyWith(
                      fontWeight: unread ? FontWeight.w800 : FontWeight.w500,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    entry.body,
                    style: theme.textTheme.bodyLarge?.copyWith(
                      color: unread
                          ? AccountColors.ink
                          : AccountColors.inkSecondary,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    istDateTime(context, entry.createdAt),
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: AccountColors.inkMuted,
                    ),
                  ),
                ],
              ),
            ),
            if (unread)
              Padding(
                padding: const EdgeInsets.only(left: 8, top: 6),
                child: ExcludeSemantics(
                  child: Icon(
                    Icons.circle,
                    key: Key('inbox-${entry.id}-unread'),
                    size: 12,
                    color: AccountColors.brandGreen,
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// The icon-well tint of an inbox `category`.
AccountTint _inboxTintOf(String category) => switch (category) {
  'order' => accountTints[0],
  'support' => accountTints[1],
  'system' => accountTints[4],
  'promo' => accountTints[2],
  _ => accountTints[3],
};

/// The home app bar's bell with the unread badge.
class InboxBellButton extends ConsumerWidget {
  const InboxBellButton({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final badge = ref.watch(inboxUnreadCountProvider).value ?? InboxBadge.none;
    return IconButton(
      key: const Key('home-appbar-inbox'),
      tooltip: badge.isEmpty
          ? l10n.inboxTitle
          : '${l10n.inboxTitle}, ${l10n.inboxUnreadBadge(badge.label)}',
      iconSize: 28,
      constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
      onPressed: () async {
        await context.push(Routes.inbox);
        ref.invalidate(inboxUnreadCountProvider);
      },
      icon: Badge(
        key: const Key('home-inbox-badge'),
        isLabelVisible: !badge.isEmpty,
        label: Text(badge.label),
        child: const Icon(Icons.notifications),
      ),
    );
  }
}
