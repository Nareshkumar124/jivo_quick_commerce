import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../app/theme.dart';
import '../../../l10n/app_localizations.dart';
import '../../../shared/format/ist_format.dart';
import '../../../shared/widgets/paged_list_view.dart';
import '../domain/rider_rating.dart';
import 'rating_providers.dart';
import '../../earnings/presentation/money_style.dart';

String ratingTagName(AppLocalizations l10n, RatingTag tag) => switch (tag) {
  RatingTag.onTime => l10n.ratingTagOnTime,
  RatingTag.politeRider => l10n.ratingTagPolite,
  RatingTag.lateDelivery => l10n.ratingTagLate,
  RatingTag.rudeRider => l10n.ratingTagRude,
  RatingTag.unknown => l10n.ratingTagOther,
};

/// "My rating" (04 §2.9, P7): the server's average and count, the tags
/// customers chose most, then the recent ratings (stars, tags, order
/// number and date; no customer data).
class MyRatingScreen extends ConsumerWidget {
  const MyRatingScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final state = ref.watch(myRatingProvider);
    final notifier = ref.read(myRatingProvider.notifier);
    final summary = state.header;
    final body = PagedListView(
      state: state,
      onRefresh: notifier.refresh,
      onLoadMore: notifier.loadMore,
      emptyText: l10n.ratingNoneYet,
      emptyIcon: Icons.star_outline,
      header: [if (summary != null) _SummaryCard(summary: summary)],
      itemBuilder: (context, rating) => _RatingTile(rating: rating),
    );
    return Scaffold(
      backgroundColor: MoneyStyle.page,
      appBar: MoneyStyle.appBar(title: Text(l10n.ratingTitle)),
      body: body,
    );
  }
}

class _Stars extends StatelessWidget {
  const _Stars({required this.halfStars, this.size = 20});

  /// 0–10 (9 = four and a half stars).
  final int halfStars;
  final double size;

  @override
  Widget build(BuildContext context) {
    // RA-21: the amber #F2A100 was 2.13:1 on white (non-text needs 3:1);
    // rider.color.cod.border is 6.33:1, also for the empty outlines.
    final color = RiderColors.of(context).codBorder;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        for (var i = 1; i <= 5; i++)
          Icon(
            halfStars >= i * 2
                ? Icons.star
                : halfStars == i * 2 - 1
                ? Icons.star_half
                : Icons.star_border,
            size: size,
            color: color,
          ),
      ],
    );
  }
}

class _SummaryCard extends StatelessWidget {
  const _SummaryCard({required this.summary});

  final RatingSummary summary;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    return MoneyCard(
      key: const Key('rating-summary'),
      color: MoneyStyle.cream,
      margin: const EdgeInsets.only(bottom: MoneyStyle.sectionGap),
      child: SizedBox(
        width: double.infinity,
        child: Column(
          children: [
            // RA-21: read as "Average rating 4.6 out of 5", not "4.6" plus
            // five unlabelled icons.
            Semantics(
              container: true,
              label: summary.average == null
                  ? null
                  : l10n.ratingAverageSemantics(summary.average!),
              child: ExcludeSemantics(
                excluding: summary.average != null,
                child: Column(
                  children: [
                    Text(
                      summary.average ?? '–',
                      key: const Key('rating-average'),
                      style: theme.textTheme.displaySmall?.copyWith(
                        color: MoneyStyle.onYellow,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    _Stars(halfStars: summary.halfStars, size: 32),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 4),
            Text(
              l10n.ratingCount(summary.count),
              key: const Key('rating-count'),
              style: theme.textTheme.bodyLarge?.copyWith(
                color: MoneyStyle.onYellow,
                fontWeight: FontWeight.w600,
              ),
            ),
            if (summary.tagCounts.isNotEmpty) ...[
              const SizedBox(height: 12),
              Wrap(
                alignment: WrapAlignment.center,
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (final t in summary.tagCounts)
                    if (t.tag != RatingTag.unknown)
                      MoneyPill(
                        key: Key('rating-tag-${t.tag.wireValue}'),
                        color: MoneyStyle.card,
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            ExcludeSemantics(
                              child: Icon(
                                t.tag.positive
                                    ? Icons.thumb_up_alt_outlined
                                    : Icons.thumb_down_alt_outlined,
                                size: 18,
                                color: t.tag.positive
                                    ? MoneyStyle.brandGreen
                                    : MoneyStyle.danger,
                              ),
                            ),
                            const SizedBox(width: 6),
                            Flexible(
                              child: Text(
                                '${ratingTagName(l10n, t.tag)} · ${t.count}',
                                style: theme.textTheme.labelLarge?.copyWith(
                                  color: MoneyStyle.ink,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _RatingTile extends StatelessWidget {
  const _RatingTile({required this.rating});

  final RiderRating rating;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final tags = [
      for (final tag in rating.tags)
        if (tag != RatingTag.unknown) ratingTagName(l10n, tag),
    ];
    return MoneyCard(
      key: Key('rating-${rating.id}'),
      child: SizedBox(
        width: double.infinity,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Semantics(
                  label: l10n.ratingStars(rating.stars),
                  child: ExcludeSemantics(
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        _Stars(halfStars: rating.stars.clamp(0, 5) * 2),
                        const SizedBox(width: 8),
                        // RA-21: the value in words too, not only stars.
                        Text(
                          l10n.ratingOutOfFive(rating.stars.clamp(0, 5)),
                          key: Key('rating-${rating.id}-value'),
                          style: theme.textTheme.bodyLarge?.copyWith(
                            fontWeight: FontWeight.w600,
                            color: RiderColors.of(context).textPrimary,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const Spacer(),
                Text(
                  istDate(context, rating.ratedAt),
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: MoneyStyle.inkMuted,
                  ),
                ),
              ],
            ),
            if (tags.isNotEmpty) ...[
              const SizedBox(height: 4),
              Text(
                tags.join(' · '),
                style: theme.textTheme.bodyLarge?.copyWith(
                  color: MoneyStyle.ink,
                ),
              ),
            ],
            if (rating.orderNumber case final number?) ...[
              const SizedBox(height: 4),
              Text(
                number,
                style: theme.textTheme.bodySmall?.copyWith(
                  color: MoneyStyle.inkSecondary,
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
