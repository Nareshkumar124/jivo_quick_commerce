import 'package:customer_app/app/bootstrap.dart';
import 'package:customer_app/l10n/generated/app_localizations.dart';
import 'package:customer_app/shared/formatting/eta_format.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

/// The delivery promise ("24 hours") and arrival time ("Tomorrow, 5:00 pm")
/// formatters: one place for every screen.
void main() {
  setUpAll(initializeFormatting);
  final l10n = lookupAppLocalizations(const Locale('en'));

  group('formatDeliveryPromise', () {
    test('under an hour: minutes', () {
      expect(formatDeliveryPromise(l10n, 1), '1 min');
      expect(formatDeliveryPromise(l10n, 14), '14 min');
      expect(formatDeliveryPromise(l10n, 59), '59 min');
    });

    test('under 48 hours: hours, rounded up', () {
      expect(formatDeliveryPromise(l10n, 60), '1 hour');
      expect(formatDeliveryPromise(l10n, 90), '2 hours');
      expect(formatDeliveryPromise(l10n, 1440), '24 hours');
      expect(formatDeliveryPromise(l10n, 2879), '48 hours');
    });

    test('48 hours or more: days, rounded up', () {
      expect(formatDeliveryPromise(l10n, 2880), '2 days');
      expect(formatDeliveryPromise(l10n, 2881), '3 days');
      expect(formatDeliveryPromise(l10n, 4320), '3 days');
    });

    test('zero or negative never shows "0 min"', () {
      expect(formatDeliveryPromise(l10n, 0), '1 min');
      expect(formatDeliveryPromise(l10n, -5), '1 min');
    });

    test('parts', () {
      expect(deliveryPromiseParts(1440), (
        unit: DeliveryPromiseUnit.hours,
        value: 24,
      ));
    });
  });

  group('formatArrival (IST)', () {
    // 2026-12-07 10:00 IST.
    final now = DateTime.utc(2026, 12, 7, 4, 30);

    String lower(DateTime eta) =>
        formatArrival(l10n, eta, now: now).toLowerCase();

    test('today', () {
      // 17:00 IST = 11:30 UTC.
      expect(lower(DateTime.utc(2026, 12, 7, 11, 30)), 'today, 5:00 pm');
    });

    test('tomorrow', () {
      expect(lower(DateTime.utc(2026, 12, 8, 11, 30)), 'tomorrow, 5:00 pm');
    });

    test('later: weekday, day and month', () {
      expect(
        lower(DateTime.utc(2026, 12, 9, 11, 30)),
        'wed, 9 dec, 5:00 pm',
      );
    });

    test('the day is the IST day, not the UTC day', () {
      // 20:00 UTC on 7 Dec is 01:30 IST on 8 Dec: tomorrow.
      expect(lower(DateTime.utc(2026, 12, 7, 20)), 'tomorrow, 1:30 am');
      // 23:00 IST on 7 Dec "now" (17:30 UTC): 8 Dec 00:30 IST is tomorrow.
      expect(
        formatArrival(
          l10n,
          DateTime.utc(2026, 12, 7, 19),
          now: DateTime.utc(2026, 12, 7, 17, 30),
        ).toLowerCase(),
        'tomorrow, 12:30 am',
      );
    });

    test('a past day shows the date', () {
      expect(lower(DateTime.utc(2026, 12, 6, 11, 30)), 'sun, 6 dec, 5:00 pm');
    });

    test('istDaysFrom', () {
      expect(istDaysFrom(now, DateTime.utc(2026, 12, 7, 18, 29)), 0);
      expect(istDaysFrom(now, DateTime.utc(2026, 12, 7, 18, 30)), 1);
    });
  });
}
