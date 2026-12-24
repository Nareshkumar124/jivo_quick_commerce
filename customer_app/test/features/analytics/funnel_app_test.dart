import 'package:customer_app/features/analytics/domain/funnel_event.dart';
import 'package:customer_app/features/analytics/presentation/funnel_tracking.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../../helpers/test_app.dart';

void main() {
  /// Sends what is queued by putting the app in the background.
  Future<void> background(WidgetTester tester) async {
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
    await tester.pump();
  }

  testWidgets('a signed-in start logs app_open, home_view and screen views; '
      'going to the background sends them', (tester) async {
    final app = TestApp(tokens: signedInTokens);
    await app.pump(tester);
    expect(app.events.batches, isEmpty); // only queued so far

    await background(tester);
    final sent = app.events.sent;
    final names = sent.map((e) => e.event).toList();
    expect(names.first, FunnelEvent.appOpen);
    expect(names, contains(FunnelEvent.homeView));
    expect(
      sent.where((e) => e.event == FunnelEvent.screenView).map(
        (e) => e.props!['screen'],
      ),
      contains('home'),
    );
    // One session for the whole run.
    expect(sent.map((e) => e.sessionId).toSet(), hasLength(1));
    // The store came from the serviceability check.
    expect(
      sent.where((e) => e.event == FunnelEvent.serviceabilityOk),
      isNotEmpty,
    );
    expect(app.events.batches.last.storeId, isNotNull);
  });

  testWidgets('signed out: the login screen logs login_view', (tester) async {
    final app = TestApp();
    await app.pump(tester);
    await background(tester);
    expect(
      app.events.sent.map((e) => e.event),
      containsAll([FunnelEvent.appOpen, FunnelEvent.loginView]),
    );
  });

  testWidgets('OTP request and verify are logged, never the phone', (
    tester,
  ) async {
    final app = TestApp();
    await app.pump(tester);
    await loginToOtp(tester, '9876543210');
    await tester.enterText(find.byKey(const Key('otp-field')), '123456');
    await tester.pumpAndSettle();
    await background(tester);

    final sent = app.events.sent;
    final names = sent.map((e) => e.event).toList();
    expect(names, contains(FunnelEvent.otpRequested));
    expect(names, contains(FunnelEvent.otpVerified));
    for (final e in sent) {
      expect('${e.props}', isNot(contains('9876543210')));
    }
  });

  /// The sent events named [event].
  List<QueuedEvent> sentOf(TestApp app, FunnelEvent event) => [
    for (final e in app.events.sent)
      if (e.event == event) e,
  ];

  Future<void> go(WidgetTester tester, String location) async {
    GoRouter.of(tester.element(find.byType(Scaffold).first)).push(location);
    await tester.pumpAndSettle();
  }

  testWidgets('product_view carries the product and its default variant', (
    tester,
  ) async {
    final app = TestApp(tokens: signedInTokens);
    await app.pump(tester);
    await go(tester, '/product/jivo-canola-oil');
    await background(tester);
    final view = sentOf(app, FunnelEvent.productView).single;
    expect(view.props, {'product_id': 1, 'variant_id': 101});
  });

  testWidgets('category_view carries the category id (after the frame)', (
    tester,
  ) async {
    final app = TestApp(tokens: signedInTokens);
    await app.pump(tester);
    await go(tester, '/category/canola-oil');
    await background(tester);
    final view = sentOf(app, FunnelEvent.categoryView).single;
    expect(view.props, {'category_id': 12});
  });

  testWidgets('search sends the query, never a phone-like one', (
    tester,
  ) async {
    final app = TestApp(tokens: signedInTokens);
    await app.pump(tester);
    await tester.tap(find.byKey(const Key('home-search')));
    await tester.pumpAndSettle();
    for (final query in ['canola', '98765 43210']) {
      await tester.enterText(find.byKey(const Key('search-field')), query);
      await tester.testTextInput.receiveAction(TextInputAction.search);
      await tester.pumpAndSettle();
    }
    await background(tester);
    final searches = sentOf(app, FunnelEvent.search);
    expect(searches.map((e) => e.props), [
      {'query': 'canola'},
      null, // the phone-like query was filtered out
    ]);
    for (final e in app.events.sent) {
      expect('${e.props}', isNot(contains('98765')));
    }
  });

  testWidgets('address_saved says create, never the address text', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(800, 2000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final app = TestApp(tokens: signedInTokens);
    await app.pump(tester);
    await go(tester, '/account/addresses/new');
    await tester.tap(find.text('Use my current location'));
    await tester.pumpAndSettle();
    for (final (key, text) in [
      ('house', 'Flat 4B'),
      ('street', 'Rose Apartments, MG Road'),
      ('city', 'New Delhi'),
      ('state', 'Delhi'),
      ('pincode', '110001'),
    ]) {
      await tester.enterText(find.byKey(Key('address-$key')), text);
    }
    await tester.tap(find.widgetWithText(FilledButton, 'Save'));
    await tester.pumpAndSettle();
    expect(app.addresses.saved, hasLength(1));
    await background(tester);

    expect(sentOf(app, FunnelEvent.addressFormView), isNotEmpty);
    expect(sentOf(app, FunnelEvent.addressSaved).single.props, {
      'step': 'create',
    });
    for (final e in app.events.sent) {
      for (final text in ['Flat 4B', 'MG Road', '110001', 'New Delhi']) {
        expect('${e.props}', isNot(contains(text)));
      }
    }
  });

  group('screen views', () {
    /// `name` or `name {props}` per event.
    late List<String> logged;
    late FunnelNavigatorObserver observer;

    setUp(() {
      logged = [];
      observer = FunnelNavigatorObserver(
        (event, props) =>
            logged.add(props == null ? event.wire : '${event.wire} $props'),
      );
    });

    Widget app() => MaterialApp(
      navigatorObservers: [observer],
      onGenerateRoute: (settings) => MaterialPageRoute<void>(
        settings: settings,
        builder: (context) => Scaffold(
          body: Column(
            children: [
              TextButton(
                onPressed: () => Navigator.pushNamed(context, 'cart'),
                child: const Text('cart'),
              ),
              TextButton(
                onPressed: () => showModalBottomSheet<void>(
                  context: context,
                  builder: (_) => const Text('sheet'),
                ),
                child: const Text('sheet'),
              ),
            ],
          ),
        ),
      ),
      initialRoute: 'home',
    );

    testWidgets('each page logs screen_view and its funnel step', (
      tester,
    ) async {
      await tester.pumpWidget(app());
      await tester.tap(find.text('cart'));
      await tester.pumpAndSettle();
      expect(logged, [
        'screen_view {screen: home}',
        'home_view',
        'screen_view {screen: cart}',
        'cart_view',
      ]);

      // Back to home: home is seen again.
      logged.clear();
      Navigator.of(tester.element(find.text('cart').last)).pop();
      await tester.pumpAndSettle();
      expect(logged, ['screen_view {screen: home}', 'home_view']);
    });

    testWidgets('a sheet opening or closing is not a page view', (
      tester,
    ) async {
      await tester.pumpWidget(app());
      logged.clear();
      await tester.tap(find.text('sheet'));
      await tester.pumpAndSettle();
      await tester.tapAt(const Offset(10, 10)); // close it
      await tester.pumpAndSettle();
      expect(logged, isEmpty);
    });

    test('funnel steps by route name', () {
      expect(funnelEventForRoute('checkout'), FunnelEvent.checkoutView);
      expect(funnelEventForRoute('location'), FunnelEvent.locationView);
      expect(funnelEventForRoute('address_new'), FunnelEvent.addressFormView);
      expect(funnelEventForRoute('address_edit'), FunnelEvent.addressFormView);
      expect(funnelEventForRoute('login'), FunnelEvent.loginView);
      expect(funnelEventForRoute('orders'), isNull);
    });
  });
}
