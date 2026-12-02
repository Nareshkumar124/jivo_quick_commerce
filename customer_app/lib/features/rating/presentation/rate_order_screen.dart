import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/redirect.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/widgets/state_views.dart';
import '../../orders/presentation/order_look.dart';
import '../domain/order_rating.dart';
import 'rating_controllers.dart';

/// Rate a delivered order and its delivery partner (`03 §2.10`, screen #30,
/// Phase 7): order stars (required), quick tags, rider stars (optional;
/// the rider tags appear once they are picked) and a comment.
class RateOrderScreen extends ConsumerStatefulWidget {
  const RateOrderScreen({required this.orderId, this.initialStars, super.key});

  final int orderId;

  /// The stars tapped on the order detail (1–5), preselected.
  final int? initialStars;

  @override
  ConsumerState<RateOrderScreen> createState() => _RateOrderScreenState();
}

class _RateOrderScreenState extends ConsumerState<RateOrderScreen> {
  final _comment = TextEditingController();

  @override
  void initState() {
    super.initState();
    final stars = widget.initialStars;
    if (stars != null && stars >= 1 && stars <= 5) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        final form = ref.read(ratingFormProvider(widget.orderId).notifier);
        if (ref.read(ratingFormProvider(widget.orderId)).orderStars == 0) {
          form.setOrderStars(stars);
        }
      });
    }
  }

  @override
  void dispose() {
    _comment.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final l10n = AppLocalizations.of(context);
    final rating = await ref
        .read(ratingFormProvider(widget.orderId).notifier)
        .submit(_comment.text);
    if (rating == null || !mounted) return;
    showMessage(context, l10n.ratingThanks);
    final router = GoRouter.of(context);
    if (router.canPop()) {
      router.pop(true);
    } else {
      router.go(Routes.order(widget.orderId));
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    final form = ref.watch(ratingFormProvider(widget.orderId));
    final controller = ref.read(ratingFormProvider(widget.orderId).notifier);
    final tags = form.offeredTags;
    final error = form.error;

    Widget header(String text) => Semantics(
      header: true,
      child: Text(
        text,
        textAlign: TextAlign.center,
        style: theme.textTheme.titleMedium?.copyWith(
          color: cc.ink,
          fontWeight: FontWeight.w800,
        ),
      ),
    );
    const sectionGap = SizedBox(height: JivoSpacing.lg);

    // Opened from a notification or the inbox on an order already rated:
    // show the rating instead of a form the server would refuse.
    final existingState = ref.watch(orderRatingProvider(widget.orderId));
    final existing = existingState.value;
    // Until it is known whether the order is rated, show neither (no form
    // flashing before the rated view, P7-TC-37). A failed read shows the
    // form: the server refuses a second rating anyway.
    if (existingState.isLoading && !existingState.hasValue) {
      return OrderPageTheme(
        child: Scaffold(
          appBar: AppBar(title: Text(l10n.rateOrderTitle)),
          body: const Center(
            child: CircularProgressIndicator(key: Key('rate-order-loading')),
          ),
        ),
      );
    }
    if (existing != null && !form.submitting) {
      return OrderPageTheme(
        child: Scaffold(
          appBar: AppBar(title: Text(l10n.rateOrderTitle)),
          body: ListView(
            key: const Key('rate-order-done'),
            padding: const EdgeInsets.fromLTRB(
              CustomerShape.screenPadding,
              JivoSpacing.md,
              CustomerShape.screenPadding,
              CustomerShape.sectionGap,
            ),
            children: [
              OrderCard(
                padding: const EdgeInsets.all(CustomerShape.screenPadding),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Center(
                      child: OrderIconWell(icon: Icons.check_circle_outline),
                    ),
                    const SizedBox(height: JivoSpacing.md),
                    header(l10n.ratedOrder(existing.orderStars)),
                    const SizedBox(height: JivoSpacing.sm),
                    StarRatingPicker(
                      value: existing.orderStars,
                      onChanged: null,
                    ),
                    if (existing.riderStars case final riderStars?) ...[
                      const SizedBox(height: JivoSpacing.lg),
                      header(l10n.ratedRider(riderStars)),
                      const SizedBox(height: JivoSpacing.sm),
                      StarRatingPicker(
                        key: const Key('rated-rider-stars'),
                        value: riderStars,
                        onChanged: null,
                      ),
                    ],
                    if (existing.tags.isNotEmpty) ...[
                      const SizedBox(height: JivoSpacing.lg),
                      Wrap(
                        alignment: WrapAlignment.center,
                        spacing: JivoSpacing.sm,
                        runSpacing: JivoSpacing.sm,
                        children: [
                          for (final tag in RatingTag.values)
                            if (existing.tags.contains(tag))
                              Chip(label: Text(ratingTagLabel(l10n, tag))),
                        ],
                      ),
                    ],
                    if (existing.comment.isNotEmpty) ...[
                      const SizedBox(height: JivoSpacing.lg),
                      Text(
                        existing.comment,
                        style: theme.textTheme.bodyMedium?.copyWith(
                          color: cc.ink,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ),
      );
    }

    return OrderPageTheme(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.rateOrderTitle)),
        body: ListView(
          key: const Key('rate-order'),
          padding: const EdgeInsets.fromLTRB(
            CustomerShape.screenPadding,
            JivoSpacing.md,
            CustomerShape.screenPadding,
            CustomerShape.sectionGap,
          ),
          children: [
            OrderCard(
              padding: const EdgeInsets.all(CustomerShape.screenPadding),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Center(
                    child: OrderIconWell(icon: Icons.shopping_bag_outlined),
                  ),
                  const SizedBox(height: JivoSpacing.md),
                  header(l10n.rateOrderQuestion),
                  const SizedBox(height: JivoSpacing.sm),
                  StarRatingPicker(
                    key: const Key('order-stars'),
                    value: form.orderStars,
                    onChanged: form.submitting
                        ? null
                        : controller.setOrderStars,
                  ),
                  if (tags.isNotEmpty) ...[
                    const SizedBox(height: JivoSpacing.lg),
                    header(
                      form.orderStars >= 4
                          ? l10n.rateTagsPositive
                          : l10n.rateTagsNegative,
                    ),
                    const SizedBox(height: JivoSpacing.md),
                    Wrap(
                      alignment: WrapAlignment.center,
                      spacing: JivoSpacing.sm,
                      runSpacing: JivoSpacing.sm,
                      children: [
                        for (final tag in tags)
                          FilterChip(
                            key: Key('tag-${tag.wireValue}'),
                            label: Text(ratingTagLabel(l10n, tag)),
                            selected: form.tags.contains(tag),
                            onSelected: form.submitting
                                ? null
                                : (_) => controller.toggleTag(tag),
                          ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
            sectionGap,
            OrderCard(
              padding: const EdgeInsets.all(CustomerShape.screenPadding),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Center(
                    child: OrderIconWell(icon: Icons.delivery_dining),
                  ),
                  const SizedBox(height: JivoSpacing.md),
                  header(l10n.rateRiderQuestion),
                  Text(
                    l10n.rateRiderOptional,
                    textAlign: TextAlign.center,
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: cc.inkSecondary,
                    ),
                  ),
                  const SizedBox(height: JivoSpacing.sm),
                  StarRatingPicker(
                    key: const Key('rider-stars'),
                    value: form.riderStars ?? 0,
                    onChanged: form.submitting
                        ? null
                        : controller.setRiderStars,
                  ),
                ],
              ),
            ),
            sectionGap,
            OrderCard(
              child: TextField(
                key: const Key('rating-comment'),
                controller: _comment,
                enabled: !form.submitting,
                minLines: 3,
                maxLines: 6,
                maxLength: ratingCommentMaxLength,
                textCapitalization: TextCapitalization.sentences,
                decoration: InputDecoration(
                  labelText: l10n.rateCommentLabel,
                  hintText: l10n.rateCommentHint,
                  alignLabelWithHint: true,
                  border: OutlineInputBorder(
                    borderRadius: BorderRadius.circular(
                      CustomerShape.buttonRadius,
                    ),
                  ),
                ),
              ),
            ),
            if (error != null) ...[
              const SizedBox(height: JivoSpacing.sm),
              Text(
                describeErrorWithDetails(context, error),
                key: const Key('rating-error'),
                style: TextStyle(color: theme.colorScheme.error),
              ),
            ],
            const SizedBox(height: JivoSpacing.lg),
            if (form.orderStars == 0)
              Padding(
                padding: const EdgeInsets.only(bottom: JivoSpacing.sm),
                child: Text(
                  l10n.rateChooseStars,
                  textAlign: TextAlign.center,
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: cc.inkSecondary,
                  ),
                ),
              ),
            BusyButton(
              key: const Key('submit-rating'),
              label: l10n.rateSubmit,
              busy: form.submitting,
              onPressed: form.canSubmit ? _submit : null,
            ),
          ],
        ),
      ),
    );
  }
}

/// Five tappable stars, each a 48 dp target announced as "N stars".
/// A null [onChanged] shows the value read-only.
class StarRatingPicker extends StatelessWidget {
  const StarRatingPicker({
    required this.value,
    required this.onChanged,
    super.key,
  });

  /// 0–5.
  final int value;
  final ValueChanged<int>? onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final color = context.customerColors.yellow;
    final onChanged = this.onChanged;
    if (onChanged == null) {
      // Read-only (CA-34): one screen-reader stop, "Rated 4 out of 5", not
      // five disabled buttons; empty stars in text.secondary, not the 38%
      // disabled colour.
      final empty = Theme.of(context).colorScheme.onSurfaceVariant;
      return Semantics(
        label: l10n.ratedOutOfFive(value),
        excludeSemantics: true,
        child: Row(
          key: const Key('stars-read-only'),
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            for (var star = 1; star <= 5; star++)
              SizedBox.square(
                key: Key('star-$star'),
                dimension: 48,
                child: Icon(
                  star <= value
                      ? Icons.star_rounded
                      : Icons.star_border_rounded,
                  size: 36,
                  color: star <= value ? color : empty,
                ),
              ),
          ],
        ),
      );
    }
    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        for (var star = 1; star <= 5; star++)
          Semantics(
            selected: star == value,
            child: IconButton(
              key: Key('star-$star'),
              constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
              iconSize: 36,
              tooltip: l10n.rateStars(star),
              onPressed: () => onChanged(star),
              icon: Icon(
                star <= value ? Icons.star_rounded : Icons.star_border_rounded,
                color: star <= value ? color : null,
              ),
            ),
          ),
      ],
    );
  }
}

String ratingTagLabel(AppLocalizations l10n, RatingTag tag) => switch (tag) {
  RatingTag.onTime => l10n.rateTagOnTime,
  RatingTag.wellPacked => l10n.rateTagWellPacked,
  RatingTag.freshProducts => l10n.rateTagFresh,
  RatingTag.politeRider => l10n.rateTagPoliteRider,
  RatingTag.lateDelivery => l10n.rateTagLate,
  RatingTag.damagedItems => l10n.rateTagDamaged,
  RatingTag.missingItems => l10n.rateTagMissing,
  RatingTag.rudeRider => l10n.rateTagRudeRider,
};
