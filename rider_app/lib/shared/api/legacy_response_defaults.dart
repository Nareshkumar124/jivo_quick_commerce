import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';

/// Fills fields a newer contract made required but an older server does not
/// send yet, so the generated client (which rejects a missing required key)
/// still reads the body.
///
/// Today: `pay_later` (RiderOffer, RiderTask, TaskHistoryDetail). Every
/// object that carries `payment_type` but no `pay_later` gets
/// `pay_later: false`: an older server has no "pay later" orders, so false
/// is exactly what it means. Nothing else is touched, and a value the
/// server did send is never changed.
///
/// Mutates [json] in place (decoded JSON is mutable) and returns it.
Object? fillLegacyDefaults(Object? json) {
  if (json is Map) {
    if (json.containsKey('payment_type') && !json.containsKey('pay_later')) {
      json['pay_later'] = false;
    }
    for (final value in json.values) {
      fillLegacyDefaults(value);
    }
  } else if (json is List) {
    for (final value in json) {
      fillLegacyDefaults(value);
    }
  }
  return json;
}

/// Applies [fillLegacyDefaults] to rider API responses (`/rider/...`)
/// before the generated client parses them.
class LegacyResponseDefaultsInterceptor extends Interceptor {
  const LegacyResponseDefaultsInterceptor();

  @override
  void onResponse(
    Response<dynamic> response,
    ResponseInterceptorHandler handler,
  ) {
    if (response.requestOptions.path.contains('/rider/')) {
      try {
        fillLegacyDefaults(response.data);
      } on Object catch (error) {
        // Deliberate: an unmodifiable body is passed on as sent; the
        // generated client then reports it as a normal parse error.
        debugPrint('LegacyResponseDefaults: ${error.runtimeType}');
      }
    }
    handler.next(response);
  }
}
