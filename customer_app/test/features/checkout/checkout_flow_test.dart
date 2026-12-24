import 'package:customer_app/app/bootstrap.dart';
import 'package:customer_app/app/redirect.dart';
import 'package:customer_app/features/analytics/domain/funnel_event.dart';
import 'package:customer_app/features/cart/data/fake_commerce_backend.dart';
import 'package:customer_app/features/cart/domain/cart.dart';
import 'package:customer_app/features/cart/presentation/cart_screen.dart';
import 'package:customer_app/features/checkout/data/fake_payment_launcher.dart';
import 'package:customer_app/features/checkout/presentation/checkout_screen.dart';
import 'package:customer_app/features/checkout/presentation/order_success_screen.dart';
import 'package:customer_app/features/checkout/presentation/payment_failed_screen.dart';
import 'package:customer_app/features/home/presentation/home_screen.dart';
import 'package:customer_app/features/location/domain/delivery_location.dart';
import 'package:customer_app/features/location/data/serviceability_repository.dart';
import 'package:customer_app/features/orders/domain/order.dart';
import 'package:customer_app/l10n/generated/app_localizations.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../helpers/test_app.dart';
import '../cart/cart_fixtures.dart';

void tallView(WidgetTester tester) {
  tester.view.physicalSize = const Size(800, 2400);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
}

/// 2 × ₹249 in the fake server cart: item total ₹498, free delivery,
/// ₹5 handling, so ₹503 to pay (the fake backend's demo rules).
Future<TestApp> appWithCart({
  FakeCommerceBackend? commerce,
  DeliveryLocation? location = testDeliveryLocation,
}) async {
  final app = TestApp(
    tokens: signedInTokens,
    commerce: commerce,
    deliveryLocation: location,
  );
  await app.cart.setQuantity(
    101,
    2,
    preview: CartLinePreview.of(oil(), 'Jivo Canola Oil'),
  );
  return app;
}

/// Starts on Home, then pushes the cart and checkout like the customer.
Future<void> openCheckout(WidgetTester tester, TestApp app) async {
  tallView(tester);
  await app.pump(tester);
  final router = GoRouter.of(tester.element(find.byType(HomeScreen)));
  router.push(Routes.cart);
  await tester.pumpAndSettle();
  router.push(Routes.checkout);
  await tester.pumpAndSettle();
  expect(find.byType(CheckoutScreen), findsOneWidget);
}

Future<void> placeOrder(WidgetTester tester) async {
  await tester.tap(find.byKey(const Key('place-order')));
  await tester.pumpAndSettle();
}

FilledButton placeButton(WidgetTester tester) => tester.widget<FilledButton>(
  find.descendant(
    of: find.byKey(const Key('place-order')),
    matching: find.byType(FilledButton),
  ),
);

void _noop(PaymentMethod? _) {}

void main() {
  setUpAll(initializeFormatting);

  testWidgets('COD goes straight to success, and the cart is cleared', (
    tester,
  ) async {
    final app = await appWithCart();
    await openCheckout(tester, app);

    expect(find.text('Pay ₹503'), findsOneWidget); // online is the default
    await tester.tap(find.byKey(const Key('pay-cod')));
    await tester.pumpAndSettle();
    expect(find.text('Place order'), findsOneWidget);
    await placeOrder(tester);

    expect(find.byType(OrderSuccessScreen), findsOneWidget);
    expect(find.text('Order placed!'), findsOneWidget);
    final number = app.cart.orders.single.number;
    expect(number, matches(RegExp(r'^JV-\d{6}-001001$')));
    expect(find.text('Order $number'), findsOneWidget);
    expect(find.textContaining('Arriving by '), findsOneWidget);
    expect(find.text('Pay ₹503 on delivery'), findsOneWidget);
    expect(app.payments.requests, isEmpty); // no gateway for COD
    final order = app.cart.orders.single;
    expect(order.status, OrderStatus.placed);
    expect(order.paymentMethod, PaymentMethod.cod);
    expect((await app.cart.load()).isEmpty, isTrue);
    expect(find.byKey(const Key('cart-bar')), findsNothing);

    // Back goes Home, never to checkout.
    await tester.tap(find.byKey(const Key('continue-shopping')));
    await tester.pumpAndSettle();
    expect(find.byType(HomeScreen), findsOneWidget);
  });

  testWidgets('online: success only after the server verifies', (tester) async {
    final app = await appWithCart();
    await openCheckout(tester, app);
    await placeOrder(tester);

    final request = app.payments.requests.single;
    expect(request.checkout.keyId, 'rzp_fake_jivo_local');
    expect(request.checkout.amountPaise, 50300); // the server's, as sent
    expect(request.grandTotal, '503.00');
    expect(find.byType(OrderSuccessScreen), findsOneWidget);
    expect(find.text('Paid ₹503 online'), findsOneWidget);
    expect(app.cart.orders.single.status, OrderStatus.placed);
  });

  testWidgets('online: a bad signature is never a success', (tester) async {
    final app = await appWithCart();
    app.onPay = (_) => FakePaymentChoice.badSignature;
    await openCheckout(tester, app);
    await placeOrder(tester);

    expect(find.byType(OrderSuccessScreen), findsNothing);
    expect(find.byType(PaymentFailedScreen), findsOneWidget);
    expect(
      find.text(
        "We couldn't confirm your payment. Please check your order status "
        'before paying again.',
      ),
      findsOneWidget,
    );
    expect(app.cart.orders.single.status, OrderStatus.paymentPending);
  });

  testWidgets('online: the SDK says success but verify fails: not a success', (
    tester,
  ) async {
    final app = await appWithCart(commerce: _VerifyDown());
    await openCheckout(tester, app);
    await placeOrder(tester);

    expect(find.byType(OrderSuccessScreen), findsNothing);
    expect(find.byType(PaymentFailedScreen), findsOneWidget);
    expect(find.text('Retry payment'), findsOneWidget);
  });

  testWidgets('cancelled payment: retry, then success', (tester) async {
    final app = await appWithCart();
    app.onPay = (_) => FakePaymentChoice.cancel;
    await openCheckout(tester, app);
    await placeOrder(tester);

    expect(find.byType(PaymentFailedScreen), findsOneWidget);
    expect(
      find.text(
        "The payment for order ${app.cart.orders.single.number} wasn't "
        'completed.',
      ),
      findsOneWidget,
    );
    expect(
      find.text('You closed the payment before it finished.'),
      findsOneWidget,
    );
    expect(find.textContaining('Pay by '), findsOneWidget);

    app.onPay = (_) => FakePaymentChoice.succeed;
    await tester.tap(find.byKey(const Key('retry-payment')));
    await tester.pumpAndSettle();
    expect(find.byType(OrderSuccessScreen), findsOneWidget);
    // The retry got a new Razorpay order from the server.
    expect(
      app.payments.requests.map((r) => r.checkout.orderId).toSet(),
      hasLength(2),
    );
    expect(app.cart.orders.single.status, OrderStatus.placed);

    // App usage events (`06 §2.7a`): order_placed sends the queue at once.
    final orderId = app.cart.orders.single.id;
    final payment = [
      for (final e in app.events.sent)
        if (const {
          FunnelEvent.placeOrderTap,
          FunnelEvent.paymentStarted,
          FunnelEvent.paymentFailed,
          FunnelEvent.orderPlaced,
        }.contains(e.event))
          '${e.event.wire} ${e.props?['step']}',
    ];
    expect(payment, [
      'place_order_tap ONLINE',
      'payment_started checkout',
      'payment_failed checkout',
      'payment_started retry',
      'order_placed ONLINE',
    ]);
    final failed = app.events.sent.singleWhere(
      (e) => e.event == FunnelEvent.paymentFailed,
    );
    expect(failed.props!['reason'], 'cancelled');
    expect(failed.props!['order_id'], orderId);
    final retried = app.events.sent.lastWhere(
      (e) => e.event == FunnelEvent.paymentStarted,
    );
    expect(retried.props!['order_id'], orderId);
    expect(
      app.events.sent
          .singleWhere((e) => e.event == FunnelEvent.orderPlaced)
          .props!['order_id'],
      orderId,
    );
  });

  testWidgets('a webhook-confirmed payment moves on to success', (
    tester,
  ) async {
    final app = await appWithCart();
    app.onPay = (_) {
      // The app never hears back, but the webhook confirms the payment.
      app.cart.confirmByWebhook(app.cart.orders.single.id);
      return FakePaymentChoice.externalWallet;
    };
    await openCheckout(tester, app);
    await placeOrder(tester);

    expect(find.byType(OrderSuccessScreen), findsOneWidget);
    expect(find.text('Order placed!'), findsOneWidget);
  });

  testWidgets('change payment method cancels the unpaid order (T5)', (
    tester,
  ) async {
    final app = await appWithCart();
    app.onPay = (_) => FakePaymentChoice.fail;
    await openCheckout(tester, app);
    await placeOrder(tester);

    await tester.tap(find.byKey(const Key('change-payment-method')));
    await tester.pumpAndSettle();
    expect(app.cart.orders.single.status, OrderStatus.cancelled);
    expect(find.byType(CheckoutScreen), findsOneWidget);
    expect((await app.cart.load()).isEmpty, isFalse); // the cart stays

    // Checkout → back → cart → back → Home.
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.byType(CartScreen), findsOneWidget);
    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.byType(HomeScreen), findsOneWidget);
  });

  testWidgets('cancel order asks first, then opens the cart', (tester) async {
    final app = await appWithCart();
    app.onPay = (_) => FakePaymentChoice.cancel;
    await openCheckout(tester, app);
    await placeOrder(tester);

    await tester.tap(find.byKey(const Key('cancel-order')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Keep order'));
    await tester.pumpAndSettle();
    expect(app.cart.orders.single.status, OrderStatus.paymentPending);

    await tester.tap(find.byKey(const Key('cancel-order')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('confirm-cancel-order')));
    await tester.pumpAndSettle();
    expect(app.cart.orders.single.status, OrderStatus.cancelled);
    expect(find.byType(CartScreen), findsOneWidget);
    expect(find.text('Order cancelled'), findsOneWidget);
  });

  testWidgets('after the payment window, the order failed (T4)', (
    tester,
  ) async {
    var now = DateTime.utc(2026, 11, 3, 10);
    final app = await appWithCart(
      commerce: FakeCommerceBackend(latency: Duration.zero, clock: () => now),
    );
    app.onPay = (_) {
      now = now.add(const Duration(minutes: 16));
      return FakePaymentChoice.cancel;
    };
    await openCheckout(tester, app);
    await placeOrder(tester);

    expect(app.cart.orders.single.status, OrderStatus.paymentFailed);
    expect(
      find.text(
        'The time to pay for order JV-261103-001001 has run out, so it wasn\'t '
        'placed. Your items are still in your cart.',
      ),
      findsOneWidget,
    );
    expect(find.byKey(const Key('retry-payment')), findsNothing);
    await tester.tap(find.byKey(const Key('back-to-cart')));
    await tester.pumpAndSettle();
    expect(find.byType(CartScreen), findsOneWidget);
  });

  testWidgets('PRICE_CHANGED refreshes the bill and says so', (tester) async {
    final app = await appWithCart();
    await openCheckout(tester, app);

    app.cart.failNext = const ApiError(code: ApiErrorCode.priceChanged);
    await placeOrder(tester);
    expect(
      find.text('Prices have changed. Please review your updated bill.'),
      findsOneWidget,
    );
    expect(find.byType(CheckoutScreen), findsOneWidget);
    expect(app.cart.orders, isEmpty);
    expect(placeButton(tester).onPressed, isNotNull); // can try again
  });

  testWidgets('online, gateway down (503): a clear message, the cart is '
      'kept, and a retry succeeds', (tester) async {
    final app = await appWithCart();
    await openCheckout(tester, app);

    app.cart.failNext = const ApiError(
      code: ApiErrorCode.serviceUnavailable,
      statusCode: 503,
    );
    await placeOrder(tester);
    expect(
      find.text(
        'Payment service is unavailable right now. Try again, or choose '
        'Cash on Delivery.',
      ),
      findsOneWidget,
    );
    expect(find.byType(CheckoutScreen), findsOneWidget);
    expect((await app.cart.load()).quantityOf(101), 2);
    expect(placeButton(tester).onPressed, isNotNull);

    await placeOrder(tester);
    expect(find.byType(OrderSuccessScreen), findsOneWidget);
  });

  testWidgets('STOCK_UNAVAILABLE goes back to the cart with the flag', (
    tester,
  ) async {
    final app = await appWithCart();
    await openCheckout(tester, app);

    app.cart.stock[101] = 1;
    await placeOrder(tester);
    expect(find.byType(CartScreen), findsOneWidget);
    expect(find.text('Only 1 available'), findsOneWidget);
    expect(app.cart.orders, isEmpty);
  });

  testWidgets('MIN_QTY_REQUIRED reloads the cart and goes back to it with '
      'the flag', (tester) async {
    final commerce = _CountingLoads();
    final app = await appWithCart(commerce: commerce);
    await openCheckout(tester, app);

    commerce.minimums[101] = 5; // raised after the line was added
    final loadsBefore = commerce.loads;
    await placeOrder(tester);
    expect(commerce.loads, greaterThan(loadsBefore), reason: 'cart reloaded');
    expect(
      find.text('You need to order at least 5 of Jivo Canola Oil 1 L.'),
      findsOneWidget,
    );
    expect(find.byType(CheckoutScreen), findsNothing, reason: 'popped');
    expect(find.byType(CartScreen), findsOneWidget);
    // The flag comes from the reloaded cart (the screen was built before).
    expect(find.text('Order at least 5'), findsOneWidget);
    expect(find.text('Update to 5'), findsOneWidget);
    expect(app.cart.orders, isEmpty);
  });

  testWidgets('MIN_UNITS_NOT_MET reloads the cart and goes back to it with '
      'the shortfall', (tester) async {
    final commerce = _CountingLoads();
    final app = await appWithCart(commerce: commerce);
    await openCheckout(tester, app);

    commerce.failNext = const ApiError(
      code: ApiErrorCode.minUnitsNotMet,
      statusCode: 422,
      details: {'min_order_units': 5, 'units_to_min_order': 3},
    );
    final loadsBefore = commerce.loads;
    await placeOrder(tester);
    expect(commerce.loads, greaterThan(loadsBefore), reason: 'cart reloaded');
    expect(
      find.text('Add 3 more items to place your order (minimum 5 items)'),
      findsOneWidget,
    );
    expect(find.byType(CheckoutScreen), findsNothing, reason: 'popped');
    expect(find.byType(CartScreen), findsOneWidget);
    expect(app.cart.orders, isEmpty);
  });

  testWidgets('double tap on Place order places one order', (tester) async {
    final app = await appWithCart();
    await openCheckout(tester, app);
    await tester.tap(find.byKey(const Key('pay-cod')));
    await tester.pumpAndSettle();

    await tester.tap(find.byKey(const Key('place-order')));
    await tester.tap(find.byKey(const Key('place-order')), warnIfMissed: false);
    await tester.pumpAndSettle();
    expect(app.cart.orders, hasLength(1));
  });

  testWidgets('COD is offered only when the server says the cart is eligible', (
    tester,
  ) async {
    final app = await appWithCart(
      commerce: FakeCommerceBackend(
        latency: Duration.zero,
        rules: const FakeBillRules(codMaxOrderValue: 10000),
      ),
    );
    await openCheckout(tester, app);
    expect(find.byKey(const Key('pay-online')), findsOneWidget);
    expect(find.byKey(const Key('pay-cod')), findsNothing);
    // Shown greyed out with the server's reason; Online stays selected.
    expect(find.byKey(const Key('pay-cod-unavailable')), findsOneWidget);
    expect(
      find.textContaining('Cash on delivery is available up to'),
      findsOneWidget,
    );
    final tile = tester.widget<RadioListTile<PaymentMethod>>(
      find.byKey(const Key('pay-cod-unavailable')),
    );
    expect(tile.enabled, isFalse);
    await tester.tap(find.byKey(const Key('pay-cod-unavailable')));
    await tester.pumpAndSettle();
    expect(
      tester
          .widget<RadioGroup<PaymentMethod>>(
            find.byType(RadioGroup<PaymentMethod>),
          )
          .groupValue,
      PaymentMethod.online,
    );
  });

  testWidgets('COD unavailable: empty message falls back, fits 2x text', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      MaterialApp(
        localizationsDelegates: AppLocalizations.localizationsDelegates,
        supportedLocales: AppLocalizations.supportedLocales,
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context)
              .copyWith(textScaler: const TextScaler.linear(2)),
          child: child!,
        ),
        home: const Scaffold(
          body: SingleChildScrollView(
            child: RadioGroup<PaymentMethod>(
              groupValue: PaymentMethod.online,
              onChanged: _noop,
              child: CodUnavailableTile(message: ' '),
            ),
          ),
        ),
      ),
    );
    expect(
      find.text("Cash on delivery isn't available for this order"),
      findsOneWidget,
    );
    expect(tester.takeException(), isNull);
  });

  testWidgets('a pin without a saved address cannot place an order', (
    tester,
  ) async {
    final app = await appWithCart(
      location: const DeliveryLocation(
        point: FakeServiceabilityRepository.storeLocation,
        title: 'Pinned location',
      ),
    );
    await openCheckout(tester, app);
    expect(find.byKey(const Key('needs-saved-address')), findsOneWidget);
    expect(placeButton(tester).onPressed, isNull);
  });
}

/// Counts `GET /cart/` loads.
class _CountingLoads extends FakeCommerceBackend {
  _CountingLoads() : super(latency: Duration.zero);

  int loads = 0;

  @override
  Future<CartSnapshot> load({int? addressId}) {
    loads++;
    return super.load(addressId: addressId);
  }
}

/// The verify endpoint can't be reached.
class _VerifyDown extends FakeCommerceBackend {
  _VerifyDown() : super(latency: Duration.zero);

  @override
  Future<PlacedOrder> verifyPayment(PaymentProof proof) async =>
      throw const ApiError(code: ApiErrorCode.network);
}
