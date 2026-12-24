import 'dart:async';
import 'dart:developer' as developer;

import '../domain/funnel_event.dart';
import 'app_event_sink.dart';

/// Sends one batch; throws on failure.
typedef EventSender =
    Future<void> Function(List<QueuedEvent> events, {int? storeId});

/// Queues app usage events and sends them in the background (`06 §2.7a`).
///
/// - [track] only adds to an in-memory queue: it never waits, throws or
///   touches the UI.
/// - The queue is sent [flushInterval] after the first queued event, as
///   soon as [flushAt] events wait, when the app goes to the background
///   ([onBackground]) and when the caller asks ([flush], e.g. after an
///   order).
/// - Batches hold at most [maxBatch] events of one store (one
///   `X-Store-Id` per request).
/// - A failed batch is tried once more on the next flush, then dropped; a
///   400 is dropped at once. After a failure the [flushAt] trigger rests
///   for [flushInterval] (back-off); the timer and [onBackground] still
///   send. The queue keeps at most [maxQueue] events (the
///   oldest go first).
/// - [sessionId] is new per app start and after [sessionTimeout] in the
///   background.
class EventTracker {
  EventTracker({
    required this._send,
    int? Function()? storeId,
    String Function()? newId,
    DateTime Function()? now,
    this.flushInterval = const Duration(seconds: 30),
    this.flushAt = 20,
    this.maxBatch = 50,
    this.maxQueue = 200,
    this.sessionTimeout = const Duration(minutes: 30),
  }) : _storeId = storeId ?? _noStore,
       _newId = newId ?? _counterId,
       _now = now ?? DateTime.now {
    _sessionId = _newId();
  }

  static int? _noStore() => null;
  static int _counter = 0;
  static String _counterId() => 'session-${++_counter}';

  final EventSender _send;
  final int? Function() _storeId;
  final String Function() _newId;
  final DateTime Function() _now;

  final Duration flushInterval;
  final int flushAt;
  final int maxBatch;
  final int maxQueue;
  final Duration sessionTimeout;

  final List<QueuedEvent> _queue = [];
  Timer? _timer;
  Future<void>? _inFlight;
  DateTime? _backgroundSince;

  /// Until then the [flushAt] trigger is skipped (a batch just failed).
  DateTime? _backoffUntil;
  bool _disposed = false;
  late String _sessionId;

  /// The current session's id.
  String get sessionId => _sessionId;

  /// Events waiting to be sent (tests).
  List<QueuedEvent> get queued => List.unmodifiable(_queue);

  /// Queues [event] with [props] (filtered by [sanitizeProps]).
  void track(FunnelEvent event, [Map<String, Object?>? props]) {
    if (_disposed) return;
    int? store;
    try {
      store = _storeId();
    } catch (_) {
      store = null;
    }
    _queue.add(
      QueuedEvent(
        event: event,
        props: sanitizeProps(props),
        sessionId: _sessionId,
        clientTs: _now().toUtc(),
        storeId: store,
      ),
    );
    _trim();
    if (_queue.length >= flushAt && !_backingOff) {
      unawaited(flush());
    } else {
      _schedule();
    }
  }

  /// Sends everything queued. Never throws; a flush already running is
  /// joined (it sends what was queued meanwhile too).
  Future<void> flush() {
    if (_disposed) return Future.value();
    final running = _inFlight;
    if (running != null) return running;
    _timer?.cancel();
    _timer = null;
    final drain = _drain();
    _inFlight = drain;
    return drain.whenComplete(() {
      _inFlight = null;
      if (_queue.isNotEmpty) _schedule();
    });
  }

  /// The app went to the background: send now, and start counting towards
  /// a new session.
  void onBackground() {
    _backgroundSince ??= _now();
    unawaited(flush());
  }

  /// The app is back. After [sessionTimeout] in the background a new
  /// session starts with `app_open`. Returns whether it did.
  bool onForeground() {
    final since = _backgroundSince;
    _backgroundSince = null;
    if (since == null || _now().difference(since) < sessionTimeout) {
      return false;
    }
    _sessionId = _newId();
    track(FunnelEvent.appOpen);
    return true;
  }

  /// Stops the timer; queued events are dropped.
  void dispose() {
    _disposed = true;
    _timer?.cancel();
    _timer = null;
    _queue.clear();
  }

  bool get _backingOff {
    final until = _backoffUntil;
    return until != null && _now().isBefore(until);
  }

  void _schedule() {
    if (_disposed || _timer != null || _queue.isEmpty) return;
    _timer = Timer(flushInterval, () {
      _timer = null;
      unawaited(flush());
    });
  }

  /// Keeps at most [maxQueue] events: the oldest are dropped.
  void _trim() {
    final extra = _queue.length - maxQueue;
    if (extra > 0) _queue.removeRange(0, extra);
  }

  Future<void> _drain() async {
    while (_queue.isNotEmpty && !_disposed) {
      final store = _queue.first.storeId;
      var count = 0;
      while (count < _queue.length &&
          count < maxBatch &&
          _queue[count].storeId == store) {
        count++;
      }
      // Out of the queue while in flight: the cap can't drop them, and new
      // events queue up behind.
      final batch = _queue.sublist(0, count);
      _queue.removeRange(0, count);
      try {
        await _send(batch, storeId: store);
        _backoffUntil = null;
      } catch (error) {
        if (_disposed) return;
        _backoffUntil = _now().add(flushInterval);
        final again = isRetryableEventFailure(error)
            ? [
                for (final e in batch)
                  if (e.attempts < 1) e.retried(),
              ]
            : const <QueuedEvent>[];
        _queue.insertAll(0, again);
        _trim();
        developer.log(
          'events batch failed (${batch.length}, '
          '${again.isEmpty ? 'dropped' : 'will retry'})',
          name: 'events',
        );
        // Wait for the next trigger rather than hammering the server.
        return;
      }
    }
  }
}
