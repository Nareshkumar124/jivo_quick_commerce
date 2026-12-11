import 'package:customer_app/app/providers.dart';
import 'package:customer_app/app/repositories.dart';
import 'package:customer_app/features/addresses/data/address_repository.dart';
import 'package:customer_app/features/addresses/domain/saved_address.dart';
import 'package:customer_app/features/auth/data/fake_token_refresher.dart';
import 'package:customer_app/features/cart/data/api_cart_repository.dart';
import 'package:customer_app/features/cart/domain/cart.dart';
import 'package:customer_app/features/catalog/data/api_catalog_repository.dart';
import 'package:customer_app/features/orders/data/api_order_history_repository.dart';
import 'package:customer_app/features/orders/domain/order.dart';
import 'package:customer_app/features/tracking/data/order_socket.dart';
import 'package:customer_app/shared/errors/report_error.dart';
import 'package:fake_async/fake_async.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jivo_api/jivo_api.dart' as api;
import 'package:jivo_core/jivo_core.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../helpers/fake_http.dart';
import '../helpers/test_config.dart';
import 'catalog/api_catalog_test.dart' show cardJson, detailJson;

/// Code-audit guards (2026-12-11): bad or unexpected server data must not
/// crash a screen, fakes never run in prod, handled errors are reported.
void main() {
  group('catalog: a product without variants', () {
    test('is dropped from lists instead of crashing a rail', () async {
      final http = FakeHttp(
        (_) => (
          200,
          {
            'count': 2,
            'next': null,
            'previous': null,
            'results': [
              {...cardJson(), 'id': 2, 'variants': <Object>[]},
              cardJson(),
            ],
          },
        ),
      );
      final page = await ApiCatalogRepository(http.api(), () => 7).products();
      expect(page.items.map((p) => p.id), [1]);
      expect(page.items.single.defaultVariant.id, 101);
    });

    test('detail is a not-found error, not a crash', () async {
      final http = FakeHttp(
        (_) => (200, {...detailJson(), 'variants': <Object>[]}),
      );
      await expectLater(
        ApiCatalogRepository(http.api(), () => 7).product('jivo-canola-oil'),
        throwsA(
          isA<ApiError>().having((e) => e.code, 'code', ApiErrorCode.notFound),
        ),
      );
    });
  });

  group('checkout: COD lookup', () {
    test('no COD entry from the server is null (COD hidden)', () {
      const snapshot = CartSnapshot(
        paymentOptions: [
          PaymentOption(method: PaymentMethod.online, available: true),
        ],
      );
      expect(snapshot.option(PaymentMethod.cod), isNull);
      expect(snapshot.offers(PaymentMethod.cod), isFalse);
    });

    test('an unavailable COD entry is found with its message', () {
      const snapshot = CartSnapshot(
        paymentOptions: [
          PaymentOption(method: PaymentMethod.online, available: true),
          PaymentOption(
            method: PaymentMethod.cod,
            available: false,
            message: 'Too high for cash',
          ),
        ],
      );
      expect(snapshot.option(PaymentMethod.cod)?.message, 'Too high for cash');
    });
  });

  test('addresses: setDefault with an unknown id is a 404', () async {
    final repository = FakeAddressRepository([
      const SavedAddress(
        id: 1,
        isDefault: true,
        input: AddressInput(
          label: AddressLabel.home,
          house: 'Flat 4B',
          buildingStreet: 'Rose Apartments, MG Road',
          city: 'New Delhi',
          state: 'Delhi',
          pincode: '110001',
          lat: 28.6,
          lng: 77.2,
        ),
      ),
    ]);
    await expectLater(
      repository.setDefault(99),
      throwsA(
        isA<ApiError>().having((e) => e.code, 'code', ApiErrorCode.notFound),
      ),
    );
    expect((await repository.list()).single.isDefault, isTrue);
  });

  group('orders: cancel reason to the generated enum', () {
    test('every app reason maps to its own value', () {
      for (final reason in CancelReason.values) {
        expect(cancelReasonToApi(reason.wireValue).value, reason.wireValue);
      }
    });

    test('an unknown value is sent as OTHER, never the generator default', () {
      expect(cancelReasonToApi('NEW_REASON'), api.CancelReasonEnum.OTHER);
      expect(
        cancelReasonToApi('unknown_default_open_api'),
        api.CancelReasonEnum.OTHER,
      );
    });
  });

  group('fake backend', () {
    Future<ProviderContainer> containerFor(AppEnv env) async {
      SharedPreferences.setMockInitialValues({});
      final container = ProviderContainer(
        overrides: [
          appEnvProvider.overrideWithValue(env),
          clientInfoProvider.overrideWithValue(testClientInfo),
          sessionProvider.overrideWithValue(
            SessionManager(
              store: InMemoryTokenStore(),
              refresher: FakeTokenRefresher(),
            ),
          ),
          appControlProvider.overrideWithValue(AppControlSignals()),
          sharedPreferencesProvider.overrideWithValue(
            await SharedPreferences.getInstance(),
          ),
        ],
      );
      addTearDown(container.dispose);
      return container;
    }

    test('prod can never select it, even with useFakeApi forced on', () async {
      // Built directly, skipping AppEnv.resolve's own prod check.
      final forced = AppEnv(
        flavor: Flavor.prod,
        apiBaseUrl: Uri.parse('https://api.example.in'),
        useFakeApi: true,
      );
      final container = await containerFor(forced);
      final fake = Provider((ref) => isFakeApi(ref));
      expect(container.read(fake), isFalse);
      expect(container.read(cartRepositoryProvider), isA<ApiCartRepository>());
    });

    test('compiled in for tests and debug builds only', () {
      // Release builds without --dart-define=FAKE_API=true compile it out.
      expect(fakeApiCompiledIn, isTrue);
    });
  });

  group('reportError', () {
    final reported = <String?>[];
    setUp(() {
      reported.clear();
      errorReporter = (error, stack, {context}) => reported.add(context);
    });
    tearDown(resetErrorReporter);

    test('passes errors with their context to the reporter', () {
      reportError(StateError('x'), StackTrace.current, context: 'Push: test');
      expect(reported, ['Push: test']);
    });

    test('a broken reporter never throws into the caller', () {
      errorReporter = (error, stack, {context}) => throw StateError('broken');
      expect(() => reportError(Exception('x'), null), returnsNormally);
    });

    test('a failed tracking socket connect is reported, then retried', () {
      fakeAsync((async) {
        var connects = 0;
        final socket = OrderSocket(
          orderId: 7,
          uri: Uri.parse('ws://test/'),
          connect: (_) async {
            connects++;
            throw StateError('offline');
          },
          token: ({String? stale}) async => 'token',
          jitter: () => 0,
        )..start();
        async.flushMicrotasks();
        expect(reported, ['Tracking socket: connect failed']);
        async.elapse(const Duration(minutes: 1));
        expect(connects, greaterThan(1));
        socket.dispose();
      });
    });
  });
}
