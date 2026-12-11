import 'package:flutter_test/flutter_test.dart';
import 'package:rider_app/features/task/data/fake_task_backend.dart';
import 'package:rider_app/features/task/domain/rider_task.dart';
import 'package:rider_app/features/task/domain/task_rules.dart';
import 'package:rider_app/features/task/domain/task_status.dart';

void main() {
  final fake = FakeTaskBackend(delay: Duration.zero);

  RiderTask task({
    PaymentType type = PaymentType.prepaid,
    bool payLater = false,
    String? amount,
  }) {
    final t = fake.newTask(
      status: TaskStatus.atCustomer,
      paymentType: type,
      payLater: payLater,
    );
    return RiderTask(
      id: t.id,
      status: t.status,
      orderNumber: t.orderNumber,
      store: t.store,
      storeProgress: t.storeProgress,
      paymentType: t.paymentType,
      payLater: t.payLater,
      items: t.items,
      customer: t.customer,
      codAmountDue: amount,
    );
  }

  group('PaymentType.fromWire', () {
    test('known values', () {
      expect(PaymentType.fromWire('PREPAID'), PaymentType.prepaid);
      expect(PaymentType.fromWire('COD'), PaymentType.cod);
    });

    test('anything else is unknown, never prepaid', () {
      expect(PaymentType.fromWire('UPI_LATER'), PaymentType.unknown);
      expect(
        PaymentType.fromWire('unknown_default_open_api'),
        PaymentType.unknown,
      );
      expect(PaymentType.fromWire(null), PaymentType.unknown);
    });
  });

  group('CodRules.collection', () {
    test('prepaid collects nothing; pay later says so', () {
      expect(CodRules.forTask(task()), Collection.nothing);
      expect(CodRules.forTask(task(payLater: true)), Collection.payLater);
      expect(Collection.payLater.collectsNothing, isTrue);
    });

    test('COD with an amount is cash', () {
      expect(
        CodRules.forTask(task(type: PaymentType.cod, amount: '249.00')),
        Collection.cash,
      );
    });

    test('unknown type, COD without an amount, or COD marked pay later: '
        'check with support', () {
      expect(
        CodRules.forTask(task(type: PaymentType.unknown)),
        Collection.checkWithSupport,
      );
      expect(
        CodRules.forTask(task(type: PaymentType.cod)),
        Collection.checkWithSupport,
      );
      expect(
        CodRules.forTask(task(type: PaymentType.cod, amount: 'abc')),
        Collection.checkWithSupport,
      );
      expect(
        CodRules.forTask(
          task(type: PaymentType.cod, payLater: true, amount: '249.00'),
        ),
        Collection.checkWithSupport,
      );
    });

    test('a collection step follows the OTP only when something must be '
        'collected or checked', () {
      expect(CodRules.needsCollectionStep(task()), isFalse);
      expect(CodRules.needsCollectionStep(task(payLater: true)), isFalse);
      expect(
        CodRules.needsCollectionStep(task(type: PaymentType.unknown)),
        isTrue,
      );
      expect(
        CodRules.needsCollectionStep(
          task(type: PaymentType.cod, amount: '249.00'),
        ),
        isTrue,
      );
    });
  });

  group('CodRules.validateDeliver', () {
    test('an unknown type never delivers, with or without a collection', () {
      final t = task(type: PaymentType.unknown);
      expect(CodRules.validateDeliver(t, null), CodProblem.checkWithSupport);
      expect(
        CodRules.validateDeliver(
          t,
          const CodCollection.cash(cashConfirmed: true),
        ),
        CodProblem.checkWithSupport,
      );
    });

    test('COD without an amount never delivers, even with cash confirmed', () {
      expect(
        CodRules.validateDeliver(
          task(type: PaymentType.cod),
          const CodCollection.cash(cashConfirmed: true),
        ),
        CodProblem.checkWithSupport,
      );
    });

    test('pay later delivers with no collection, refuses one', () {
      final t = task(payLater: true);
      expect(CodRules.validateDeliver(t, null), isNull);
      expect(
        CodRules.validateDeliver(t, const CodCollection.upi()),
        CodProblem.notCod,
      );
    });

    test('the deliver payload carries cod only for a COD order', () {
      final cod = task(type: PaymentType.cod, amount: '249.00');
      final payload = CodRules.deliverPayload(
        cod,
        const CodCollection.cash(cashConfirmed: true),
      );
      expect(payload.mode, CodMode.cash);
      expect(payload.amount, '249.00');

      final later = CodRules.deliverPayload(task(payLater: true), null);
      expect(later.mode, isNull);
      expect(later.amount, isNull);
    });
  });
}
