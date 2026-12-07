import 'package:intl/intl.dart';

import '../../l10n/generated/app_localizations.dart';
import 'formatters.dart';

/// The unit a delivery promise is shown in.
enum DeliveryPromiseUnit { minutes, hours, days }

/// Splits the server's `eta_minutes` (serviceability) into the unit and
/// value to show: under an hour in minutes, under 48 hours in hours, else
/// in days. Partial hours and days round up, so the app never promises
/// sooner than the server (90 → 2 hours, 1440 → 24 hours, 2880 → 2 days).
/// Display only: the number is the server's.
({DeliveryPromiseUnit unit, int value}) deliveryPromiseParts(int minutes) {
  final m = minutes < 1 ? 1 : minutes;
  if (m < 60) return (unit: DeliveryPromiseUnit.minutes, value: m);
  if (m < 48 * 60) {
    return (unit: DeliveryPromiseUnit.hours, value: (m + 59) ~/ 60);
  }
  return (unit: DeliveryPromiseUnit.days, value: (m + 1439) ~/ 1440);
}

/// `eta_minutes` as text: "14 min", "24 hours", "3 days".
String formatDeliveryPromise(AppLocalizations l10n, int minutes) {
  final parts = deliveryPromiseParts(minutes);
  return switch (parts.unit) {
    DeliveryPromiseUnit.minutes => l10n.etaDurationMinutes(parts.value),
    DeliveryPromiseUnit.hours => l10n.etaDurationHours(parts.value),
    DeliveryPromiseUnit.days => l10n.etaDurationDays(parts.value),
  };
}

/// Whole IST calendar days from [now] to [instant] (0 = same IST day,
/// 1 = the next, -1 = the day before).
int istDaysFrom(DateTime now, DateTime instant) {
  final a = toIst(now);
  final b = toIst(instant);
  return DateTime.utc(
    b.year,
    b.month,
    b.day,
  ).difference(DateTime.utc(a.year, a.month, a.day)).inDays;
}

/// When an order arrives (its `eta_at`, UTC), in IST: "Today, 5:00 pm",
/// "Tomorrow, 5:00 pm", else "Tue, 8 Dec, 5:00 pm". Pair it with
/// `orderArrivingBy` for "Arriving by …". [now] defaults to the device
/// clock.
String formatArrival(
  AppLocalizations l10n,
  DateTime etaAt, {
  DateTime? now,
}) {
  final time = formatTime(etaAt);
  return switch (istDaysFrom(now ?? DateTime.now(), etaAt)) {
    0 => l10n.arrivalToday(time),
    1 => l10n.arrivalTomorrow(time),
    _ => l10n.arrivalOnDate(
      DateFormat('EEE, d MMM', kDisplayLocale).format(toIst(etaAt)),
      time,
    ),
  };
}
