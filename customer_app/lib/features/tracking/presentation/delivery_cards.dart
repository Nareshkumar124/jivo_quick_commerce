import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/providers.dart';
import '../../../app/theme.dart';
import '../../../l10n/generated/app_localizations.dart';
import '../../../shared/formatting/formatters.dart';
import '../../orders/domain/order.dart';
import '../../orders/domain/order_history.dart';
import '../../orders/presentation/order_look.dart';
import '../domain/order_track.dart';

/// The delivery OTP, shown prominently while the order is out for
/// delivery (`03 §2.10`; the server sends it only then, `06 §2.6`).
/// Used on live tracking and on the order detail.
class DeliveryOtpCard extends StatelessWidget {
  const DeliveryOtpCard({required this.otp, this.atDoor = false, super.key});

  final String otp;

  /// The rider is at the door: a border and a stronger title.
  final bool atDoor;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    // Home's deep green with the code in sunny yellow.
    return OrderCard(
      key: const Key('delivery-otp'),
      color: cc.deepGreen,
      side: atDoor ? BorderSide(color: cc.yellow, width: 2) : BorderSide.none,
      padding: const EdgeInsets.all(CustomerShape.screenPadding),
      child: Padding(
        padding: EdgeInsets.zero,
        child: Column(
          children: [
            Text(
              atDoor ? l10n.trackingOtpAtDoorTitle : l10n.trackingOtpTitle,
              textAlign: TextAlign.center,
              style: theme.textTheme.titleSmall?.copyWith(
                color: Colors.white,
                fontWeight: atDoor ? FontWeight.w800 : FontWeight.w700,
              ),
            ),
            const SizedBox(height: JivoSpacing.xs),
            Semantics(
              label: l10n.trackingOtpSemantics(otp.split('').join(' ')),
              child: ExcludeSemantics(
                child: FittedBox(
                  fit: BoxFit.scaleDown,
                  child: Text(
                    otp,
                    key: const Key('delivery-otp-code'),
                    maxLines: 1,
                    style: theme.textTheme.displaySmall?.copyWith(
                      color: cc.yellow,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 8,
                      fontFeatures: const [FontFeature.tabularFigures()],
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(height: JivoSpacing.xs),
            Text(
              l10n.trackingOtpHint,
              textAlign: TextAlign.center,
              style: theme.textTheme.bodySmall?.copyWith(
                color: Colors.white.withValues(alpha: 0.85),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// The assigned rider: photo (or a placeholder), name, when the location
/// was last seen, and a call button (`03 §2.10`).
class RiderCard extends ConsumerWidget {
  const RiderCard({required this.rider, this.canCall = true, super.key});

  final TrackRider rider;

  /// False hides the call button (DL-56: only while out for delivery).
  final bool canCall;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppLocalizations.of(context);
    final phone = rider.phone;
    final updatedAt = rider.updatedAt;
    final theme = Theme.of(context);
    final cc = context.customerColors;
    return OrderCard(
      padding: const EdgeInsets.symmetric(
        horizontal: JivoSpacing.lg,
        vertical: JivoSpacing.xs,
      ),
      child: ListTile(
        key: const Key('rider-card'),
        contentPadding: EdgeInsets.zero,
        leading: RiderAvatar(photoUrl: rider.photoUrl),
        title: Text(
          rider.name,
          style: theme.textTheme.titleMedium?.copyWith(
            color: cc.ink,
            fontWeight: FontWeight.w800,
          ),
        ),
        subtitle: Text(
          style: theme.textTheme.bodySmall?.copyWith(color: cc.inkSecondary),
          switch ((rider.vehicle, updatedAt)) {
            (final RiderVehicle v, _) => l10n.trackingRiderWithVehicle(
              vehicleLabel(l10n, v),
            ),
            (null, final DateTime at) => l10n.trackingRiderUpdated(
              _whenText(l10n, at),
            ),
            (null, null) => l10n.trackingRiderLabel,
          },
        ),
        trailing: !canCall || phone == null || phone.isEmpty
            ? null
            : IconButton.filled(
                key: const Key('call-rider'),
                tooltip: l10n.trackingCallRider(rider.name),
                constraints: const BoxConstraints(minWidth: 48, minHeight: 48),
                style: IconButton.styleFrom(
                  backgroundColor: cc.brandGreen,
                  foregroundColor: Colors.white,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(
                      CustomerShape.buttonRadius,
                    ),
                  ),
                ),
                icon: const Icon(Icons.call),
                onPressed: () => ref
                    .read(urlOpenerProvider)
                    .open(Uri(scheme: 'tel', path: phone)),
              ),
      ),
    );
  }
}

/// The rider's vehicle in words (T-821).
String vehicleLabel(AppLocalizations l10n, RiderVehicle vehicle) =>
    switch (vehicle) {
      RiderVehicle.bicycle => l10n.trackingVehicleBicycle,
      RiderVehicle.eBike => l10n.trackingVehicleEBike,
      RiderVehicle.motorbike => l10n.trackingVehicleMotorbike,
      RiderVehicle.scooter => l10n.trackingVehicleScooter,
    };

/// "just now", "5 min ago" or "at 3:45 pm" (IST), from the phone's clock.
String _whenText(AppLocalizations l10n, DateTime at) {
  final minutes = DateTime.now().toUtc().difference(at.toUtc()).inMinutes;
  if (minutes < 1) return l10n.trackingJustNow;
  if (minutes < 60) return l10n.trackingMinutesAgo(minutes);
  return l10n.trackingAtTime(formatTime(at));
}

/// The rider's photo in a circle; a person icon without one or when it
/// fails to load. Only `https` photos are loaded. Decorative.
class RiderAvatar extends StatelessWidget {
  const RiderAvatar({required this.photoUrl, super.key});

  final String? photoUrl;

  @override
  Widget build(BuildContext context) {
    final cc = context.customerColors;
    final placeholder = CircleAvatar(
      radius: 22,
      backgroundColor: cc.mintTint,
      child: Icon(Icons.person, color: cc.brandGreen),
    );
    final url = photoUrl;
    final uri = url == null ? null : Uri.tryParse(url);
    if (uri == null || uri.scheme != 'https' || uri.host.isEmpty) {
      return placeholder;
    }
    return ClipOval(
      child: SizedBox.square(
        dimension: 44,
        child: Image.network(
          url!,
          key: const Key('rider-photo'),
          cacheWidth: (44 * MediaQuery.devicePixelRatioOf(context)).round(),
          fit: BoxFit.cover,
          excludeFromSemantics: true,
          errorBuilder: (_, _, _) => placeholder,
          loadingBuilder: (context, child, progress) =>
              progress == null ? child : placeholder,
        ),
      ),
    );
  }
}

/// The refund line for a failed or returned delivery, from the server's
/// payment status and `amount_refunded` (never computed here). Null when
/// the server has nothing to say yet.
String? refundNoteFor(AppLocalizations l10n, OrderDetail order) {
  if (order.paymentMethod == PaymentMethod.cod) {
    return order.paymentStatus == PaymentStatus.codCollected
        ? null
        : l10n.nothingToPay;
  }
  final refunded = formatRupeesOrNull(order.amountRefunded);
  return switch (order.paymentStatus) {
    PaymentStatus.refundPending => l10n.refundNoteStarted,
    PaymentStatus.refunded || PaymentStatus.partiallyRefunded
        when refunded != null =>
      l10n.refundNoteDone(refunded),
    _ => null,
  };
}

/// Explains the delivery step under the status: picked up, arriving,
/// delivery failed (with the refund note) or returned (`03 §2.10`).
class DeliveryStageCard extends StatelessWidget {
  const DeliveryStageCard({required this.stage, this.refundNote, super.key});

  final DeliveryStage stage;

  /// Shown for a failed or returned delivery only.
  final String? refundNote;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final failed =
        stage == DeliveryStage.failed || stage == DeliveryStage.returned;
    final (icon, title, body) = switch (stage) {
      DeliveryStage.pickedUp => (
        Icons.delivery_dining,
        l10n.deliveryStagePickedUpTitle,
        l10n.deliveryStagePickedUpBody,
      ),
      DeliveryStage.arriving => (
        Icons.person_pin_circle_outlined,
        l10n.deliveryStageArrivingTitle,
        l10n.deliveryStageArrivingBody,
      ),
      DeliveryStage.failed => (
        Icons.error_outline,
        l10n.deliveryStageFailedTitle,
        l10n.deliveryStageFailedBody,
      ),
      DeliveryStage.returned => (
        Icons.assignment_return_outlined,
        l10n.deliveryStageReturnedTitle,
        l10n.deliveryStageReturnedBody,
      ),
    };
    final note = failed ? refundNote : null;
    final cc = context.customerColors;
    final foreground = failed ? scheme.onErrorContainer : cc.ink;
    return Semantics(
      liveRegion: true,
      container: true,
      child: OrderCard(
        key: Key('delivery-stage-${stage.name}'),
        color: failed ? scheme.errorContainer : cc.mintTint,
        child: Padding(
          padding: EdgeInsets.zero,
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              OrderIconWell(
                icon: icon,
                size: 40,
                background: cc.cardSurface,
                foreground: failed ? scheme.onErrorContainer : cc.brandGreen,
              ),
              const SizedBox(width: JivoSpacing.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: theme.textTheme.titleSmall?.copyWith(
                        color: foreground,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    Text(
                      body,
                      style: theme.textTheme.bodyMedium?.copyWith(
                        color: foreground,
                      ),
                    ),
                    if (note != null) ...[
                      const SizedBox(height: JivoSpacing.xs),
                      Text(
                        note,
                        key: const Key('delivery-refund-note'),
                        style: theme.textTheme.bodyMedium?.copyWith(
                          color: foreground,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// "Pay ₹X to the rider" for a cash-on-delivery order, with the server's
/// amount ([OrderDetail.codAmountDue]) as sent.
class CodDueCard extends StatelessWidget {
  const CodDueCard({required this.amount, super.key});

  /// The server's 2-decimal amount string.
  final String amount;

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context);
    final theme = Theme.of(context);
    final cc = context.customerColors;
    return OrderCard(
      key: const Key('cod-due'),
      child: Padding(
        padding: EdgeInsets.zero,
        child: Row(
          children: [
            OrderIconWell(
              icon: Icons.payments_outlined,
              background: cc.creamTint,
              foreground: cc.amberInk,
            ),
            const SizedBox(width: JivoSpacing.md),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    l10n.codPayRiderTitle(displayRupees(amount)),
                    key: const Key('cod-due-amount'),
                    style: theme.textTheme.titleSmall?.copyWith(
                      color: cc.ink,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                  Text(
                    l10n.codPayRiderHint,
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: cc.inkSecondary,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
