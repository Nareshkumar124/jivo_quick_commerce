// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'app_event_in_request.dart';

// **************************************************************************
// CopyWithGenerator
// **************************************************************************

abstract class _$AppEventInRequestCWProxy {
  AppEventInRequest name(String name);

  AppEventInRequest deviceId(String deviceId);

  AppEventInRequest sessionId(String? sessionId);

  AppEventInRequest props(Map<String, Object>? props);

  AppEventInRequest clientTs(DateTime? clientTs);

  /// This function **does support** nullification of nullable fields. All `null` values passed to `non-nullable` fields will be ignored. You can also use `AppEventInRequest(...).copyWith.fieldName(...)` to override fields one at a time with nullification support.
  ///
  /// Usage
  /// ```dart
  /// AppEventInRequest(...).copyWith(id: 12, name: "My name")
  /// ````
  AppEventInRequest call({
    String name,
    String deviceId,
    String? sessionId,
    Map<String, Object>? props,
    DateTime? clientTs,
  });
}

/// Proxy class for `copyWith` functionality. This is a callable class and can be used as follows: `instanceOfAppEventInRequest.copyWith(...)`. Additionally contains functions for specific fields e.g. `instanceOfAppEventInRequest.copyWith.fieldName(...)`
class _$AppEventInRequestCWProxyImpl implements _$AppEventInRequestCWProxy {
  const _$AppEventInRequestCWProxyImpl(this._value);

  final AppEventInRequest _value;

  @override
  AppEventInRequest name(String name) => this(name: name);

  @override
  AppEventInRequest deviceId(String deviceId) => this(deviceId: deviceId);

  @override
  AppEventInRequest sessionId(String? sessionId) => this(sessionId: sessionId);

  @override
  AppEventInRequest props(Map<String, Object>? props) => this(props: props);

  @override
  AppEventInRequest clientTs(DateTime? clientTs) => this(clientTs: clientTs);

  @override
  /// This function **does support** nullification of nullable fields. All `null` values passed to `non-nullable` fields will be ignored. You can also use `AppEventInRequest(...).copyWith.fieldName(...)` to override fields one at a time with nullification support.
  ///
  /// Usage
  /// ```dart
  /// AppEventInRequest(...).copyWith(id: 12, name: "My name")
  /// ````
  AppEventInRequest call({
    Object? name = const $CopyWithPlaceholder(),
    Object? deviceId = const $CopyWithPlaceholder(),
    Object? sessionId = const $CopyWithPlaceholder(),
    Object? props = const $CopyWithPlaceholder(),
    Object? clientTs = const $CopyWithPlaceholder(),
  }) {
    return AppEventInRequest(
      name: name == const $CopyWithPlaceholder()
          ? _value.name
          // ignore: cast_nullable_to_non_nullable
          : name as String,
      deviceId: deviceId == const $CopyWithPlaceholder()
          ? _value.deviceId
          // ignore: cast_nullable_to_non_nullable
          : deviceId as String,
      sessionId: sessionId == const $CopyWithPlaceholder()
          ? _value.sessionId
          // ignore: cast_nullable_to_non_nullable
          : sessionId as String?,
      props: props == const $CopyWithPlaceholder()
          ? _value.props
          // ignore: cast_nullable_to_non_nullable
          : props as Map<String, Object>?,
      clientTs: clientTs == const $CopyWithPlaceholder()
          ? _value.clientTs
          // ignore: cast_nullable_to_non_nullable
          : clientTs as DateTime?,
    );
  }
}

extension $AppEventInRequestCopyWith on AppEventInRequest {
  /// Returns a callable class that can be used as follows: `instanceOfAppEventInRequest.copyWith(...)` or like so:`instanceOfAppEventInRequest.copyWith.fieldName(...)`.
  // ignore: library_private_types_in_public_api
  _$AppEventInRequestCWProxy get copyWith =>
      _$AppEventInRequestCWProxyImpl(this);
}

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

AppEventInRequest _$AppEventInRequestFromJson(Map<String, dynamic> json) =>
    $checkedCreate(
      'AppEventInRequest',
      json,
      ($checkedConvert) {
        $checkKeys(json, requiredKeys: const ['name', 'device_id']);
        final val = AppEventInRequest(
          name: $checkedConvert('name', (v) => v as String),
          deviceId: $checkedConvert('device_id', (v) => v as String),
          sessionId: $checkedConvert('session_id', (v) => v as String?),
          props: $checkedConvert(
            'props',
            (v) => (v as Map<String, dynamic>?)?.map(
              (k, e) => MapEntry(k, e as Object),
            ),
          ),
          clientTs: $checkedConvert(
            'client_ts',
            (v) => v == null ? null : DateTime.parse(v as String),
          ),
        );
        return val;
      },
      fieldKeyMap: const {
        'deviceId': 'device_id',
        'sessionId': 'session_id',
        'clientTs': 'client_ts',
      },
    );

Map<String, dynamic> _$AppEventInRequestToJson(AppEventInRequest instance) =>
    <String, dynamic>{
      'name': instance.name,
      'device_id': instance.deviceId,
      'session_id': ?instance.sessionId,
      'props': ?instance.props,
      'client_ts': ?instance.clientTs?.toIso8601String(),
    };
