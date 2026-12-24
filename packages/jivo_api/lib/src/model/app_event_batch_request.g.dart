// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'app_event_batch_request.dart';

// **************************************************************************
// CopyWithGenerator
// **************************************************************************

abstract class _$AppEventBatchRequestCWProxy {
  AppEventBatchRequest events(List<AppEventInRequest> events);

  /// This function **does support** nullification of nullable fields. All `null` values passed to `non-nullable` fields will be ignored. You can also use `AppEventBatchRequest(...).copyWith.fieldName(...)` to override fields one at a time with nullification support.
  ///
  /// Usage
  /// ```dart
  /// AppEventBatchRequest(...).copyWith(id: 12, name: "My name")
  /// ````
  AppEventBatchRequest call({List<AppEventInRequest> events});
}

/// Proxy class for `copyWith` functionality. This is a callable class and can be used as follows: `instanceOfAppEventBatchRequest.copyWith(...)`. Additionally contains functions for specific fields e.g. `instanceOfAppEventBatchRequest.copyWith.fieldName(...)`
class _$AppEventBatchRequestCWProxyImpl
    implements _$AppEventBatchRequestCWProxy {
  const _$AppEventBatchRequestCWProxyImpl(this._value);

  final AppEventBatchRequest _value;

  @override
  AppEventBatchRequest events(List<AppEventInRequest> events) =>
      this(events: events);

  @override
  /// This function **does support** nullification of nullable fields. All `null` values passed to `non-nullable` fields will be ignored. You can also use `AppEventBatchRequest(...).copyWith.fieldName(...)` to override fields one at a time with nullification support.
  ///
  /// Usage
  /// ```dart
  /// AppEventBatchRequest(...).copyWith(id: 12, name: "My name")
  /// ````
  AppEventBatchRequest call({Object? events = const $CopyWithPlaceholder()}) {
    return AppEventBatchRequest(
      events: events == const $CopyWithPlaceholder()
          ? _value.events
          // ignore: cast_nullable_to_non_nullable
          : events as List<AppEventInRequest>,
    );
  }
}

extension $AppEventBatchRequestCopyWith on AppEventBatchRequest {
  /// Returns a callable class that can be used as follows: `instanceOfAppEventBatchRequest.copyWith(...)` or like so:`instanceOfAppEventBatchRequest.copyWith.fieldName(...)`.
  // ignore: library_private_types_in_public_api
  _$AppEventBatchRequestCWProxy get copyWith =>
      _$AppEventBatchRequestCWProxyImpl(this);
}

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

AppEventBatchRequest _$AppEventBatchRequestFromJson(
  Map<String, dynamic> json,
) => $checkedCreate('AppEventBatchRequest', json, ($checkedConvert) {
  $checkKeys(json, requiredKeys: const ['events']);
  final val = AppEventBatchRequest(
    events: $checkedConvert(
      'events',
      (v) => (v as List<dynamic>)
          .map((e) => AppEventInRequest.fromJson(e as Map<String, dynamic>))
          .toList(),
    ),
  );
  return val;
});

Map<String, dynamic> _$AppEventBatchRequestToJson(
  AppEventBatchRequest instance,
) => <String, dynamic>{
  'events': instance.events.map((e) => e.toJson()).toList(),
};
