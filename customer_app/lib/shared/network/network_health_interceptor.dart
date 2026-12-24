import 'package:dio/dio.dart';
import 'package:jivo_core/jivo_core.dart';

/// Tells `NetworkHealth` (CA-02) whether each request reached the server:
/// a response (any status) is an answer; a network error or a timeout is a
/// failure; a cancelled request is neither.
///
/// A request with `extra[ignoreKey] == true` never reports a failure (a
/// background request whose loss the screens don't need to show, e.g. app
/// usage events); its answers still count.
class NetworkHealthInterceptor extends Interceptor {
  NetworkHealthInterceptor({required this.onFailed, required this.onAnswered});

  /// `RequestOptions.extra` flag: don't report this request's failures.
  static const ignoreKey = 'jivo.networkHealth.ignoreFailures';

  final void Function() onFailed;
  final void Function() onAnswered;

  @override
  void onResponse(
    Response<dynamic> response,
    ResponseInterceptorHandler handler,
  ) {
    onAnswered();
    handler.next(response);
  }

  @override
  void onError(DioException err, ErrorInterceptorHandler handler) {
    if (err.response != null) {
      onAnswered();
    } else if (err.requestOptions.extra[ignoreKey] == true) {
      // Not this request's business.
    } else {
      switch (ApiError.fromDioException(err).code) {
        case ApiErrorCode.network || ApiErrorCode.timeout:
          onFailed();
        case _:
          break;
      }
    }
    handler.next(err);
  }
}
