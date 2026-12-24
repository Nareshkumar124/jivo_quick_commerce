import 'package:customer_app/features/analytics/data/event_tracker.dart';
import 'package:customer_app/features/analytics/domain/funnel_event.dart';
import 'package:dio/dio.dart';
import 'package:fake_async/fake_async.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../helpers/recording_event_sink.dart';

void main() {
  late RecordingEventSink sink;
  late DateTime clock;
  late int ids;
  int? store;

  EventTracker tracker({int flushAt = 20}) {
    final t = EventTracker(
      send: sink.send,
      storeId: () => store,
      newId: () => 'session-${++ids}',
      now: () => clock,
      flushAt: flushAt,
    );
    addTearDown(t.dispose);
    return t;
  }

  setUp(() {
    sink = RecordingEventSink();
    clock = DateTime.utc(2026, 12, 24, 10);
    ids = 0;
    store = null;
  });

  group('queueing', () {
    test('track only queues: nothing is sent before a flush trigger', () {
      final t = tracker()..track(FunnelEvent.homeView);
      expect(sink.batches, isEmpty);
      final queued = t.queued.single;
      expect(queued.event, FunnelEvent.homeView);
      expect(queued.sessionId, 'session-1');
      expect(queued.clientTs, clock);
      expect(queued.clientTs.isUtc, isTrue);
    });

    test('each event keeps the store it happened at', () {
      store = 7;
      final t = tracker()..track(FunnelEvent.homeView);
      store = null;
      t.track(FunnelEvent.locationView);
      expect(t.queued.map((e) => e.storeId), [7, null]);
    });

    test('a store lookup that throws still queues the event', () {
      final t = EventTracker(
        send: sink.send,
        storeId: () => throw StateError('no delivery state'),
      );
      addTearDown(t.dispose);
      t.track(FunnelEvent.appOpen);
      expect(t.queued.single.storeId, isNull);
    });

    test('the queue keeps the newest 200 events', () {
      final t = tracker(flushAt: 1000);
      for (var i = 0; i < 230; i++) {
        t.track(FunnelEvent.search, {'quantity': i});
      }
      expect(t.queued, hasLength(200));
      expect(t.queued.first.props, {'quantity': 30});
      expect(t.queued.last.props, {'quantity': 229});
    });
  });

  group('flush triggers', () {
    test('the 20th queued event sends the queue', () async {
      final t = tracker();
      for (var i = 0; i < 19; i++) {
        t.track(FunnelEvent.screenView, {'screen': 'home'});
      }
      await Future<void>.delayed(Duration.zero);
      expect(sink.batches, isEmpty);
      t.track(FunnelEvent.screenView, {'screen': 'cart'});
      await Future<void>.delayed(Duration.zero);
      expect(sink.batches.single.events, hasLength(20));
      expect(t.queued, isEmpty);
    });

    test('30 s after the first queued event, the queue is sent', () {
      fakeAsync((async) {
        final t = tracker()..track(FunnelEvent.appOpen);
        async.elapse(const Duration(seconds: 29));
        expect(sink.batches, isEmpty);
        t.track(FunnelEvent.homeView);
        async.elapse(const Duration(seconds: 1));
        expect(sink.sent.map((e) => e.event), [
          FunnelEvent.appOpen,
          FunnelEvent.homeView,
        ]);
        // Nothing queued: no timer keeps running.
        expect(async.pendingTimers, isEmpty);
      });
    });

    test('going to the background sends at once', () async {
      final t = tracker()..track(FunnelEvent.cartView);
      t.onBackground();
      await Future<void>.delayed(Duration.zero);
      expect(sink.sent.single.event, FunnelEvent.cartView);
    });

    test('dispose stops the timer and drops the queue', () {
      fakeAsync((async) {
        final t = tracker()..track(FunnelEvent.appOpen);
        t.dispose();
        async.elapse(const Duration(minutes: 1));
        expect(sink.batches, isEmpty);
        expect(async.pendingTimers, isEmpty);
        t.track(FunnelEvent.homeView); // ignored after dispose
        expect(t.queued, isEmpty);
      });
    });
  });

  group('batching', () {
    test('batches hold at most 50 events', () async {
      final t = tracker(flushAt: 1000);
      for (var i = 0; i < 120; i++) {
        t.track(FunnelEvent.screenView, {'screen': 'home'});
      }
      await t.flush();
      expect(sink.batches.map((b) => b.events.length), [50, 50, 20]);
    });

    test('one store per batch, in order', () async {
      final t = tracker(flushAt: 1000);
      store = null;
      t.track(FunnelEvent.appOpen);
      store = 3;
      t
        ..track(FunnelEvent.homeView)
        ..track(FunnelEvent.cartView);
      store = 4;
      t.track(FunnelEvent.homeView);
      await t.flush();
      expect(sink.batches.map((b) => (b.storeId, b.events.length)), [
        (null, 1),
        (3, 2),
        (4, 1),
      ]);
    });

    test('a flush while one is running joins it', () async {
      final t = tracker()..track(FunnelEvent.appOpen);
      final first = t.flush();
      final second = t.flush();
      t.track(FunnelEvent.homeView); // queued while in flight
      await Future.wait([first, second]);
      expect(sink.sent.map((e) => e.event), [
        FunnelEvent.appOpen,
        FunnelEvent.homeView,
      ]);
    });
  });

  group('failures', () {
    DioException http(int status) => DioException(
      requestOptions: RequestOptions(path: '/api/v1/events/'),
      response: Response<Object>(
        requestOptions: RequestOptions(path: '/api/v1/events/'),
        statusCode: status,
      ),
      type: DioExceptionType.badResponse,
    );

    test('a failed batch is retried once, then dropped', () async {
      final t = tracker()..track(FunnelEvent.addToCart, {'variant_id': 1});
      sink.failWith = DioException(
        requestOptions: RequestOptions(path: '/api/v1/events/'),
        type: DioExceptionType.connectionError,
      );
      await t.flush(); // never throws
      expect(t.queued.single.attempts, 1);
      await t.flush();
      expect(t.queued, isEmpty);
      expect(sink.batches, isEmpty);
    });

    test('a retried batch goes out when the server is back', () async {
      final t = tracker()..track(FunnelEvent.addToCart, {'variant_id': 1});
      sink.failWith = http(503);
      await t.flush();
      sink.failWith = null;
      t.track(FunnelEvent.cartView);
      await t.flush();
      expect(sink.sent.map((e) => e.event), [
        FunnelEvent.addToCart,
        FunnelEvent.cartView,
      ]);
    });

    test('429 is retried; 400 is dropped at once', () async {
      final t = tracker()..track(FunnelEvent.appOpen);
      sink.failWith = http(429);
      await t.flush();
      expect(t.queued, hasLength(1));

      final u = tracker()..track(FunnelEvent.appOpen);
      sink.failWith = http(400);
      await u.flush();
      expect(u.queued, isEmpty);

      final v = tracker()..track(FunnelEvent.appOpen);
      sink.failWith = const ApiError(
        code: ApiErrorCode.validationError,
        statusCode: 400,
      );
      await v.flush();
      expect(v.queued, isEmpty);
    });

    test('a failed batch stops the flush until the next trigger', () async {
      final t = tracker(flushAt: 1000);
      for (var i = 0; i < 60; i++) {
        t.track(FunnelEvent.screenView, {'screen': 'home'});
      }
      sink.failWith = http(500);
      await t.flush();
      // The first batch is back in front, the second never went.
      expect(t.queued, hasLength(60));
      expect(t.queued.take(50).every((e) => e.attempts == 1), isTrue);
      expect(t.queued.skip(50).every((e) => e.attempts == 0), isTrue);
    });
  });

  group('back-off', () {
    test('after a failed batch the 20-event trigger rests for 30 s; '
        'the timer and the background still send', () {
      fakeAsync((async) {
        final t = tracker();
        sink.failWith = StateError('offline');
        for (var i = 0; i < 20; i++) {
          t.track(FunnelEvent.screenView, {'screen': 'home'});
        }
        async.flushMicrotasks();
        expect(sink.batches, isEmpty);
        expect(t.queued, hasLength(20)); // back for one retry
        sink.failWith = null;

        // 20+ queued, but backing off: no new send per event.
        t
          ..track(FunnelEvent.homeView)
          ..track(FunnelEvent.cartView);
        async.flushMicrotasks();
        expect(sink.batches, isEmpty);

        // The background still sends.
        t.onBackground();
        async.flushMicrotasks();
        expect(sink.sent, hasLength(22));
      });
    });

    test('the timer sends during the back-off, then the trigger is back', () {
      fakeAsync((async) {
        final t = tracker();
        sink.failWith = StateError('offline');
        for (var i = 0; i < 20; i++) {
          t.track(FunnelEvent.screenView, {'screen': 'home'});
        }
        async.flushMicrotasks();
        sink.failWith = null;
        t.track(FunnelEvent.homeView);
        async.flushMicrotasks();
        expect(sink.batches, isEmpty);

        // 30 s later the timer sends what waited.
        clock = clock.add(const Duration(seconds: 30));
        async.elapse(const Duration(seconds: 30));
        expect(sink.sent, hasLength(21));

        // The send worked: 20 queued events trigger a send again.
        for (var i = 0; i < 20; i++) {
          t.track(FunnelEvent.screenView, {'screen': 'cart'});
        }
        async.flushMicrotasks();
        expect(sink.sent, hasLength(41));
      });
    });
  });

  group('sessions', () {
    test('a new session after 30 minutes in the background', () {
      final t = tracker();
      expect(t.sessionId, 'session-1');

      t.onBackground();
      clock = clock.add(const Duration(minutes: 29));
      expect(t.onForeground(), isFalse);
      expect(t.sessionId, 'session-1');

      t.onBackground();
      clock = clock.add(const Duration(minutes: 30));
      expect(t.onForeground(), isTrue);
      expect(t.sessionId, 'session-2');
      final open = t.queued.last;
      expect(open.event, FunnelEvent.appOpen);
      expect(open.sessionId, 'session-2');
    });

    test('resumed without having been in the background: same session', () {
      final t = tracker();
      expect(t.onForeground(), isFalse);
      expect(t.sessionId, 'session-1');
    });
  });

  group('props', () {
    test('only whitelisted keys and scalar values are kept', () {
      expect(
        sanitizeProps({
          'product_id': 12,
          'variant_id': 34,
          'quantity': 2,
          'amount': '249.00',
          'screen': 'home',
          'name': 'Asha', // not a known key
          'phone': '+919876543210',
          'address': 'Flat 4B',
          'step': ['a'], // not a scalar
          'reason': null,
          'error_code': true,
        }),
        {
          'product_id': 12,
          'variant_id': 34,
          'quantity': 2,
          'amount': '249.00',
          'screen': 'home',
          'error_code': true,
        },
      );
    });

    test('ids stay JSON numbers', () {
      final props = sanitizeProps({'order_id': 5012, 'category_id': 3})!;
      expect(props['order_id'], isA<int>());
      expect(props['category_id'], isA<int>());
    });

    test('phone-like and email-like strings are never kept', () {
      expect(sanitizeProps({'query': '98765 43210'}), isNull);
      expect(sanitizeProps({'query': '+91 (987) 654-3210'}), isNull);
      expect(sanitizeProps({'query': 'asha@example.com'}), isNull);
      expect(sanitizeProps({'reason': 'a\u0000b'}), isNull);
      // Short numbers are fine (a pack size, an amount).
      expect(sanitizeProps({'query': 'oil 5 l 2024'}), {
        'query': 'oil 5 l 2024',
      });
    });

    test('query is cut to 60 characters, other strings to 100', () {
      final long = 'a' * 150;
      final props = sanitizeProps({'query': long, 'reason': long})!;
      expect((props['query']! as String).length, 60);
      expect((props['reason']! as String).length, 100);
    });

    test('blank strings, NaN and empty maps give nothing', () {
      expect(sanitizeProps({'query': '   '}), isNull);
      expect(sanitizeProps({'amount': double.nan}), isNull);
      expect(sanitizeProps(const {}), isNull);
      expect(sanitizeProps(null), isNull);
    });

    test('track applies the filter', () {
      final t = tracker()
        ..track(FunnelEvent.search, {'query': 'canola', 'name': 'x'});
      expect(t.queued.single.props, {'query': 'canola'});
    });

    test('every event name is the server\'s whitelist', () {
      expect(FunnelEvent.values.map((e) => e.wire).toSet(), {
        'app_open',
        'login_view',
        'otp_requested',
        'otp_verified',
        'location_view',
        'serviceability_ok',
        'serviceability_fail',
        'home_view',
        'category_view',
        'product_view',
        'search',
        'add_to_cart',
        'remove_from_cart',
        'cart_view',
        'checkout_view',
        'address_form_view',
        'address_saved',
        'place_order_tap',
        'order_placed',
        'order_failed',
        'payment_started',
        'payment_failed',
        'screen_view',
      });
    });
  });
}
