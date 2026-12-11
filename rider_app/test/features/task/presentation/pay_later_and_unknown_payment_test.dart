import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:rider_app/features/offers/presentation/offer_screen.dart';
import 'package:rider_app/features/task/data/fake_task_backend.dart';
import 'package:rider_app/features/task/domain/rider_task.dart';
import 'package:rider_app/features/task/domain/task_status.dart';

import '../../../helpers/rider_app_harness.dart';

Finder byKey(String key) => find.byKey(Key(key));

/// Code audit: staff "pay later" orders (`pay_later`) and payment types
/// this version does not know.
void main() {
  late RiderTestHarness h;

  setUp(() => h = RiderTestHarness());

  Future<void> tap(WidgetTester tester, String key) async {
    await tester.tap(byKey(key));
    await tester.pumpAndSettle();
  }

  Future<void> openOffer(
    WidgetTester tester, {
    bool payLater = false,
    PaymentType? paymentType,
  }) async {
    await h.signedInBefore('+919811122231');
    await h.pump(tester);
    h.tasks.simulateOffer(payLater: payLater, paymentType: paymentType);
    await pumpFor(tester, const Duration(milliseconds: 300));
    expect(find.byType(OfferScreen), findsOneWidget);
  }

  Future<void> resume(
    WidgetTester tester,
    TaskStatus status, {
    bool payLater = false,
    PaymentType? paymentType,
  }) async {
    h.tasks.seedTask(
      h.tasks.newTask(
        status: status,
        payLater: payLater,
        paymentType: paymentType,
      ),
    );
    await h.signedInBefore('+919811122231');
    await h.pump(tester);
  }

  group('offer', () {
    testWidgets('pay later: "Pay later — don\'t collect cash", not Prepaid', (
      tester,
    ) async {
      await openOffer(tester, payLater: true);
      expect(find.text("Pay later — don't collect cash"), findsOneWidget);
      expect(find.text('Prepaid · nothing to collect'), findsNothing);
    });

    testWidgets('an unknown payment type: check with support', (tester) async {
      await openOffer(tester, paymentType: PaymentType.unknown);
      expect(find.text('Check with support before delivering'), findsOneWidget);
      expect(find.text('Prepaid · nothing to collect'), findsNothing);
    });
  });

  group('task', () {
    testWidgets('pay later on the way and at the door; the OTP delivers with '
        'no cash', (tester) async {
      await resume(tester, TaskStatus.pickedUp, payLater: true);
      expect(byKey('pay-later-notice'), findsOneWidget);
      expect(byKey('cod-banner'), findsNothing);

      await tap(tester, 'task-arrived-customer');
      expect(byKey('pay-later-notice'), findsOneWidget);

      await tester.enterText(
        byKey('delivery-otp'),
        FakeTaskBackend.deliveryOtp,
      );
      await tester.pump();
      await tap(tester, 'task-deliver');
      expect(h.tasks.calls, contains('deliver prepaid null'));
      expect(find.text('Delivered!'), findsOneWidget);
    });

    testWidgets('an unknown payment type is never delivered as prepaid: '
        'check with support, deliver blocked', (tester) async {
      await resume(
        tester,
        TaskStatus.atCustomer,
        paymentType: PaymentType.unknown,
      );
      expect(byKey('payment-check-support'), findsOneWidget);
      expect(byKey('task-deliver'), findsNothing);

      await tester.enterText(
        byKey('delivery-otp'),
        FakeTaskBackend.deliveryOtp,
      );
      await tester.pump();
      await tap(tester, 'otp-continue');

      expect(byKey('payment-check-support'), findsOneWidget);
      expect(byKey('cod-amount-missing'), findsNothing);
      expect(byKey('cod-cash'), findsNothing);
      expect(byKey('cod-upi'), findsNothing);
      expect(byKey('cod-refresh'), findsOneWidget);
      expect(h.tasks.calls, isNot(contains(startsWith('deliver'))));
    });
  });
}
