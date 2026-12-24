import 'dart:developer' as developer;

import 'package:dio/dio.dart';
import 'package:jivo_api/jivo_api.dart'
    show AppEventBatchRequest, AppEventInRequest, JivoApi;
import 'package:jivo_core/jivo_core.dart';

import '../../../shared/network/network_health_interceptor.dart';
import '../domain/funnel_event.dart';

/// Where batches of app usage events go.
abstract interface class AppEventSink {
  /// Sends [events] (1-50, oldest first) recorded at [storeId]. Throws on
  /// any failure; the tracker decides whether to retry.
  Future<void> send(List<QueuedEvent> events, {int? storeId});
}

/// `POST /api/v1/events/` (`events_create`, `06 §2.7a`) on the shared Dio,
/// so the `X-App-*` headers and the app-control interceptor apply.
///
/// The access token is added here by hand, never through
/// `AuthInterceptor`: the endpoint ignores a bad token (no 401), and this
/// way a background batch can never start a token refresh or end the
/// session. The request is also kept out of the offline banner's health
/// signal: a lost batch says nothing the screens need to show.
class ApiAppEventSink implements AppEventSink {
  ApiAppEventSink(
    this._api, {
    required this._deviceId,
    required this._accessToken,
  });

  final JivoApi _api;
  final String Function() _deviceId;
  final String? Function() _accessToken;

  @override
  Future<void> send(List<QueuedEvent> events, {int? storeId}) async {
    final deviceId = _deviceId();
    final token = _accessToken();
    await _api.getAnalyticsApi().eventsCreate(
      appEventBatchRequest: AppEventBatchRequest(
        events: [
          for (final e in events)
            AppEventInRequest(
              name: e.event.wire,
              deviceId: deviceId,
              sessionId: e.sessionId,
              props: e.props,
              clientTs: e.clientTs,
            ),
        ],
      ),
      xStoreId: storeId,
      headers: {if (token != null) 'Authorization': 'Bearer $token'},
      extra: const {NetworkHealthInterceptor.ignoreKey: true},
    );
  }
}

/// Dev `FAKE_API` builds: events go to the debug log, never the network.
class LogAppEventSink implements AppEventSink {
  const LogAppEventSink();

  @override
  Future<void> send(List<QueuedEvent> events, {int? storeId}) async {
    for (final e in events) {
      developer.log(
        '${e.event.wire} ${e.props ?? const {}} store=$storeId',
        name: 'events',
      );
    }
  }
}

/// Whether a failed send may work later. A 400 (`VALIDATION_ERROR`) will
/// not: that batch is dropped at once.
bool isRetryableEventFailure(Object error) {
  final status = error is DioException
      ? error.response?.statusCode
      : error is ApiError
      ? error.statusCode
      : null;
  return status == null || status == 429 || status >= 500 || status == 408;
}
