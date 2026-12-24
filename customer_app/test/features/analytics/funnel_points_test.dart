import 'package:customer_app/app/providers.dart';
import 'package:customer_app/app/repositories.dart';
import 'package:customer_app/features/analytics/data/event_tracker.dart';
import 'package:customer_app/features/analytics/domain/funnel_event.dart';
import 'package:customer_app/features/analytics/presentation/funnel_tracking.dart';
import 'package:customer_app/features/cart/data/fake_commerce_backend.dart';
import 'package:customer_app/features/cart/domain/cart.dart';
import 'package:customer_app/features/cart/presentation/cart_controller.dart';
import 'package:customer_app/features/checkout/data/fake_payment_launcher.dart';
import 'package:customer_app/features/checkout/presentation/checkout_controller.dart';
import 'package:customer_app/features/orders/domain/order.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../helpers/recording_event_sink.dart';
import '../cart/cart_fixtures.dart';

/// The fake server; [failures] are thrown by `POST /orders/` first.
class _Backend extends FakeCommerceBackend {
  _Backend() : super(latency: Duration.zero);

  final failures = <Object>[];

  @override
  Future<PlacedOrder> placeOrder(
    PlaceOrderRequest request, {
    required String idempotencyKey,
  }) {
    if (failures.isNotEmpty) throw failures.removeAt(0);
    return super.placeOrder(request, idempotencyKey: idempotencyKey);
  }
}

void main() {
  late _Backend backend;
  late RecordingEventSink sink;
  late EventTracker tracker;
  late ProviderContainer container;
  late FakePaymentChoice payment;
  var issued = 0;

  setUp(() async {
    backend = _Backend();
    sink = RecordingEventSink();
    payment = FakePaymentChoice.succeed;
    tracker = EventTracker(send: sink.send, flushAt: 1000);
    container = ProviderContainer(
      overrides: [
        cartRepositoryProvider.overrideWithValue(backend),
        orderRepositoryProvider.overrideWithValue(backend),
        paymentLauncherProvider.overrideWithValue(
          FakePaymentLauncher(choose: (_) async => payment),
        ),
        analyticsProvider.overrideWithValue(const NoopAnalyticsClient()),
        idempotencyKeyProvider.overrideWithValue(() => 'key-${++issued}'),
        cartAvailableProvider.overrideWithValue(false),
        eventTrackerProvider.overrideWithValue(tracker),
      ],
    );
    addTearDown(container.dispose);
    addTearDown(tracker.dispose);
  });

  /// Everything logged so far, sent or still queued, oldest first.
  List<QueuedEvent> logged() => [...sink.sent, ...tracker.queued];

  List<FunnelEvent> names() => [for (final e in logged()) e.event];

  QueuedEvent only(FunnelEvent event) =>
      logged().singleWhere((e) => e.event == event);

  group('cart', () {
    CartController cart() => container.read(cartProvider.notifier);

    test('add and remove log the variant and the units changed', () async {
      final variant = oil();
      await cart().setVariantQuantity(variant, 2, productName: 'Canola');
      await cart().setVariantQuantity(variant, 3);
      await cart().setVariantQuantity(variant, 0);

      final events = logged()
          .where(
            (e) =>
                e.event == FunnelEvent.addToCart ||
                e.event == FunnelEvent.removeFromCart,
          )
          .toList();
      expect(events.map((e) => e.event), [
        FunnelEvent.addToCart,
        FunnelEvent.addToCart,
        FunnelEvent.removeFromCart,
      ]);
      expect(events.map((e) => e.props!['quantity']), [2, 1, 3]);
      for (final e in events) {
        // A JSON number, never a string.
        expect(e.props!['variant_id'], 101);
      }
    });

    test('a refused change logs nothing', () async {
      await cart().setVariantQuantity(oil(), 0); // already 0: no call
      expect(
        names().where(
          (e) => e == FunnelEvent.addToCart || e == FunnelEvent.removeFromCart,
        ),
        isEmpty,
      );
    });
  });

  group('checkout', () {
    Future<void> withCart() async {
      await backend.setQuantity(
        101,
        2,
        preview: CartLinePreview.of(oil(), 'Jivo Canola Oil'),
      );
    }

    CheckoutController checkout() => container.read(checkoutProvider.notifier);

    Future<void> place() =>
        checkout().placeOrder(addressId: 1, expectedGrandTotal: '503.00');

    test('COD: place_order_tap, then order_placed (sent at once)', () async {
      await withCart();
      checkout().selectMethod(PaymentMethod.cod);
      await place();

      expect(names(), [FunnelEvent.placeOrderTap, FunnelEvent.orderPlaced]);
      expect(only(FunnelEvent.placeOrderTap).props, {
        'amount': '503.00',
        'step': 'COD',
      });
      final placed = only(FunnelEvent.orderPlaced);
      expect(placed.props!['order_id'], isA<int>());
      expect(placed.props!['step'], 'COD');
      // order_placed flushes: nothing waits 30 s.
      await Future<void>.delayed(Duration.zero);
      expect(tracker.queued, isEmpty);
      expect(sink.sent.last.event, FunnelEvent.orderPlaced);
    });

    test(
      'ONLINE paid: payment_started before order_placed, no failure',
      () async {
        await withCart();
        await place();
        expect(names(), [
          FunnelEvent.placeOrderTap,
          FunnelEvent.paymentStarted,
          FunnelEvent.orderPlaced,
        ]);
        final started = only(FunnelEvent.paymentStarted);
        expect(started.props!['order_id'], isA<int>());
        expect(started.props!['step'], 'checkout');
      },
    );

    test('ONLINE cancelled: payment_failed with the reason', () async {
      await withCart();
      payment = FakePaymentChoice.cancel;
      await place();
      expect(names(), [
        FunnelEvent.placeOrderTap,
        FunnelEvent.paymentStarted,
        FunnelEvent.paymentFailed,
      ]);
      final failed = only(FunnelEvent.paymentFailed);
      expect(failed.props!['reason'], 'cancelled');
      expect(failed.props!['order_id'], isA<int>());
    });

    test('a refused order logs order_failed with the server code', () async {
      await withCart();
      backend.failures.add(
        const ApiError(
          code: ApiErrorCode.stockUnavailable,
          rawCode: 'STOCK_UNAVAILABLE',
          statusCode: 409,
        ),
      );
      await place();
      expect(names(), [FunnelEvent.placeOrderTap, FunnelEvent.orderFailed]);
      expect(only(FunnelEvent.orderFailed).props, {
        'error_code': 'STOCK_UNAVAILABLE',
        'step': 'place_order',
      });
    });

    test('no answer (timeout, network, 5xx): no order_failed, the order '
        'may exist', () async {
      await withCart();
      backend.failures.addAll(const [
        ApiError(code: ApiErrorCode.timeout),
        ApiError(code: ApiErrorCode.network),
        ApiError(code: ApiErrorCode.serverError, statusCode: 502),
      ]);
      for (var i = 0; i < 3; i++) {
        await place();
        checkout().acknowledge();
      }
      expect(names(), [
        FunnelEvent.placeOrderTap,
        FunnelEvent.placeOrderTap,
        FunnelEvent.placeOrderTap,
      ]);
    });
  });
}
