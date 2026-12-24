import 'dart:convert';

import 'package:customer_app/features/analytics/data/app_event_sink.dart';
import 'package:customer_app/features/analytics/domain/funnel_event.dart';
import 'package:customer_app/features/checkout/domain/idempotency_key.dart';
import 'package:customer_app/shared/network/network_health_interceptor.dart';
import 'package:customer_app/shared/storage/app_flags.dart';
import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jivo_core/jivo_core.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../helpers/fake_http.dart';

QueuedEvent _event(
  FunnelEvent event, [
  Map<String, Object>? props,
]) => QueuedEvent(
  event: event,
  props: props,
  sessionId: 'a1b2c3d4-0000-4000-8000-000000000001',
  clientTs: DateTime.utc(2026, 12, 24, 10, 15, 42),
);

void main() {
  late FakeHttp http;
  String? token;

  ApiAppEventSink sink() => ApiAppEventSink(
    http.api(),
    deviceId: () => '3f6c2a1e-9b4d-4c1a-8f2e-7d5b6a9c0e11',
    accessToken: () => token,
  );

  setUp(() {
    token = null;
    http = FakeHttp((_) => (202, {'accepted': 1, 'skipped': 0}));
  });

  test('POST /events/ with the contract\'s body shape', () async {
    await sink().send([
      _event(FunnelEvent.appOpen),
      _event(FunnelEvent.addToCart, {
        'product_id': 12,
        'variant_id': 34,
        'quantity': 1,
      }),
    ], storeId: 7);

    final request = http.requests.single;
    expect(request.method, 'POST');
    expect(request.path, '/api/v1/events/');
    expect('${request.headers['X-Store-Id']}', '7');
    expect(request.headers['X-App-Name'], 'customer');
    expect(request.headers.containsKey('Authorization'), isFalse);

    final events = http.body(0)['events']! as List<Object?>;
    expect(events, [
      {
        'name': 'app_open',
        'device_id': '3f6c2a1e-9b4d-4c1a-8f2e-7d5b6a9c0e11',
        'session_id': 'a1b2c3d4-0000-4000-8000-000000000001',
        'client_ts': '2026-12-24T10:15:42.000Z',
      },
      {
        'name': 'add_to_cart',
        'device_id': '3f6c2a1e-9b4d-4c1a-8f2e-7d5b6a9c0e11',
        'session_id': 'a1b2c3d4-0000-4000-8000-000000000001',
        // Ids stay JSON numbers on the wire.
        'props': {'product_id': 12, 'variant_id': 34, 'quantity': 1},
        'client_ts': '2026-12-24T10:15:42.000Z',
      },
    ]);
  });

  test('signed in: the token goes along; no store, no X-Store-Id', () async {
    token = 'access-1';
    await sink().send([_event(FunnelEvent.homeView)]);
    final request = http.requests.single;
    expect(request.headers['Authorization'], 'Bearer access-1');
    expect(request.headers.containsKey('X-Store-Id'), isFalse);
  });

  test('failures are kept out of the offline banner', () async {
    await sink().send([_event(FunnelEvent.homeView)]);
    expect(
      http.requests.single.extra[NetworkHealthInterceptor.ignoreKey],
      isTrue,
    );
  });

  test('a 400 or 429 throws (the tracker decides), never a 401 refresh', () async {
    http = FakeHttp(
      (_) => (
        429,
        {
          'error': {
            'code': 'RATE_LIMITED',
            'message': 'Too many requests.',
            'details': <String, Object>{},
          },
        },
      ),
    );
    await expectLater(
      sink().send([_event(FunnelEvent.homeView)]),
      throwsA(isA<DioException>()),
    );
    expect(http.requests, hasLength(1));
  });

  test('retryable failures: none, network, 408, 429, 5xx; not 400', () {
    DioException status(int code) => DioException(
      requestOptions: RequestOptions(),
      response: Response<Object>(
        requestOptions: RequestOptions(),
        statusCode: code,
      ),
    );
    expect(isRetryableEventFailure(StateError('x')), isTrue);
    expect(
      isRetryableEventFailure(
        DioException(
          requestOptions: RequestOptions(),
          type: DioExceptionType.connectionTimeout,
        ),
      ),
      isTrue,
    );
    expect(isRetryableEventFailure(status(408)), isTrue);
    expect(isRetryableEventFailure(status(429)), isTrue);
    expect(isRetryableEventFailure(status(503)), isTrue);
    expect(isRetryableEventFailure(status(400)), isFalse);
    expect(
      isRetryableEventFailure(
        const ApiError(code: ApiErrorCode.validationError, statusCode: 400),
      ),
      isFalse,
    );
  });

  group('device id', () {
    test('made once per install and kept', () async {
      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final flags = AppFlags(prefs);
      final first = flags.analyticsDeviceId(newIdempotencyKey);
      expect(first, matches(RegExp(r'^[A-Za-z0-9._:-]{8,64}$')));
      expect(flags.analyticsDeviceId(() => 'other-id-123'), first);
      expect(prefs.getString(AppFlags.analyticsDeviceIdKey), first);
    });

    test('a kept value that is not a valid id is replaced', () async {
      SharedPreferences.setMockInitialValues({
        AppFlags.analyticsDeviceIdKey: 'bad id',
      });
      final flags = AppFlags(await SharedPreferences.getInstance());
      expect(flags.analyticsDeviceId(() => 'fresh-id-123'), 'fresh-id-123');
    });
  });

  test('the debug sink never throws', () async {
    await const LogAppEventSink().send([_event(FunnelEvent.appOpen)]);
    expect(jsonEncode(_event(FunnelEvent.appOpen).props), 'null');
  });
}
