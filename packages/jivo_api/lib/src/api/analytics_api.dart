// ignore_for_file: type=lint, unused_import, duplicate_ignore
//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

import 'dart:async';

// ignore: unused_import
import 'dart:convert';

import 'package:jivo_api/src/deserialize.dart';
import 'package:dio/dio.dart';

import 'package:jivo_api/src/model/app_event_batch_request.dart';
import 'package:jivo_api/src/model/app_event_batch_result.dart';
import 'package:jivo_api/src/model/error_envelope.dart';

class AnalyticsApi {
  final Dio _dio;

  const AnalyticsApi(this._dio);

  /// Send app usage events (batch)
  /// First-party usage events for the customer funnel. Queue events on the device and send them in batches of 1-50 (e.g. every 30 s, on app pause, and after &#x60;order_placed&#x60;). Fire and forget: on any error, drop or retry the batch later; never block the UI.  **Auth optional.** Works before login. Send the access token when signed in: a valid token links the events to the user; an invalid or expired one is ignored (the events are stored anonymously, never 401). &#x60;X-Store-Id&#x60; is optional: a valid one links the events to that store, a bad one is ignored.  **Names:** &#x60;app_open&#x60;, &#x60;login_view&#x60;, &#x60;otp_requested&#x60;, &#x60;otp_verified&#x60;, &#x60;location_view&#x60;, &#x60;serviceability_ok&#x60;, &#x60;serviceability_fail&#x60;, &#x60;home_view&#x60;, &#x60;category_view&#x60;, &#x60;product_view&#x60;, &#x60;search&#x60;, &#x60;add_to_cart&#x60;, &#x60;remove_from_cart&#x60;, &#x60;cart_view&#x60;, &#x60;checkout_view&#x60;, &#x60;address_form_view&#x60;, &#x60;address_saved&#x60;, &#x60;place_order_tap&#x60;, &#x60;order_placed&#x60;, &#x60;order_failed&#x60;, &#x60;payment_started&#x60;, &#x60;payment_failed&#x60;, &#x60;screen_view&#x60;. Unknown names are skipped and counted in &#x60;skipped&#x60;.  **Privacy:** only the documented &#x60;props&#x60; keys are kept; never send names, phone numbers, emails or address text. Events are deleted after 180 days.  Rate limit: per device (or user) and per IP; 429 &#x60;RATE_LIMITED&#x60;.
  ///
  /// Parameters:
  /// * [appEventBatchRequest]
  /// * [xStoreId] - Optional: the store from the serviceability check.
  /// * [cancelToken] - A [CancelToken] that can be used to cancel the operation
  /// * [headers] - Can be used to add additional headers to the request
  /// * [extras] - Can be used to add flags to the request
  /// * [validateStatus] - A [ValidateStatus] callback that can be used to determine request success based on the HTTP status of the response
  /// * [onSendProgress] - A [ProgressCallback] that can be used to get the send progress
  /// * [onReceiveProgress] - A [ProgressCallback] that can be used to get the receive progress
  ///
  /// Returns a [Future] containing a [Response] with a [AppEventBatchResult] as data
  /// Throws [DioException] if API call or serialization fails
  Future<Response<AppEventBatchResult>> eventsCreate({
    required AppEventBatchRequest appEventBatchRequest,
    int? xStoreId,
    CancelToken? cancelToken,
    Map<String, dynamic>? headers,
    Map<String, dynamic>? extra,
    ValidateStatus? validateStatus,
    ProgressCallback? onSendProgress,
    ProgressCallback? onReceiveProgress,
  }) async {
    final _path = r'/api/v1/events/';
    final _options = Options(
      method: r'POST',
      headers: <String, dynamic>{
        if (xStoreId != null) r'X-Store-Id': xStoreId,
        ...?headers,
      },
      extra: <String, dynamic>{'secure': <Map<String, String>>[], ...?extra},
      contentType: 'application/json',
      validateStatus: validateStatus,
    );

    dynamic _bodyData;

    try {
      _bodyData = jsonEncode(appEventBatchRequest);
    } catch (error, stackTrace) {
      throw DioException(
        requestOptions: _options.compose(_dio.options, _path),
        type: DioExceptionType.unknown,
        error: error,
        stackTrace: stackTrace,
      );
    }

    final _response = await _dio.request<Object>(
      _path,
      data: _bodyData,
      options: _options,
      cancelToken: cancelToken,
      onSendProgress: onSendProgress,
      onReceiveProgress: onReceiveProgress,
    );

    AppEventBatchResult? _responseData;

    try {
      final rawData = _response.data;
      _responseData = rawData == null
          ? null
          : deserialize<AppEventBatchResult, AppEventBatchResult>(
              rawData,
              'AppEventBatchResult',
              growable: true,
            );
    } catch (error, stackTrace) {
      throw DioException(
        requestOptions: _response.requestOptions,
        response: _response,
        type: DioExceptionType.unknown,
        error: error,
        stackTrace: stackTrace,
      );
    }

    return Response<AppEventBatchResult>(
      data: _responseData,
      headers: _response.headers,
      isRedirect: _response.isRedirect,
      requestOptions: _response.requestOptions,
      redirects: _response.redirects,
      statusCode: _response.statusCode,
      statusMessage: _response.statusMessage,
      extra: _response.extra,
    );
  }
}
