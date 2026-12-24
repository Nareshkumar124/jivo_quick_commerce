// ignore_for_file: type=lint, unused_import, duplicate_ignore
//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:copy_with_extension/copy_with_extension.dart';
import 'package:json_annotation/json_annotation.dart';

part 'app_event_in_request.g.dart';

@CopyWith()
@JsonSerializable(
  checked: true,
  createToJson: true,
  disallowUnrecognizedKeys: false,
  explicitToJson: true,
)
class AppEventInRequest {
  /// Returns a new [AppEventInRequest] instance.
  AppEventInRequest({
    required this.name,

    required this.deviceId,

    this.sessionId,

    this.props,

    this.clientTs,
  });

  /// Event name from the whitelist (`app_open`, `home_view`, `add_to_cart`, ...; see the endpoint description). Unknown names are skipped, not an error.
  @JsonKey(name: r'name', required: true, includeIfNull: false)
  final String name;

  /// Random id (a UUID) the app generates once per install and keeps. Never a hardware id, phone number or advertising id. 8-64 characters: letters, digits, `.` `_` `:` `-`.
  @JsonKey(name: r'device_id', required: true, includeIfNull: false)
  final String deviceId;

  /// Random id per app session (new after 30 min in the background). Optional.
  @JsonKey(name: r'session_id', required: false, includeIfNull: false)
  final String? sessionId;

  /// Small details. Only these keys are kept: `screen`, `product_id`, `variant_id`, `category_id`, `quantity`, `query`, `error_code`, `order_id`, `amount`, `step`, `reason`. Values must be strings, numbers or booleans. `query` is cut to 60 characters, other strings to 100; a value that looks like a phone number or an email is dropped. At most 1 KB after filtering. Never send names, phones or address text.
  @JsonKey(name: r'props', required: false, includeIfNull: false)
  final Map<String, Object>? props;

  /// When it happened on the device (ISO 8601, UTC). Optional.
  @JsonKey(name: r'client_ts', required: false, includeIfNull: false)
  final DateTime? clientTs;

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is AppEventInRequest &&
          other.name == name &&
          other.deviceId == deviceId &&
          other.sessionId == sessionId &&
          other.props == props &&
          other.clientTs == clientTs;

  @override
  int get hashCode =>
      name.hashCode +
      deviceId.hashCode +
      (sessionId == null ? 0 : sessionId.hashCode) +
      props.hashCode +
      (clientTs == null ? 0 : clientTs.hashCode);

  factory AppEventInRequest.fromJson(Map<String, dynamic> json) =>
      _$AppEventInRequestFromJson(json);

  Map<String, dynamic> toJson() => _$AppEventInRequestToJson(this);

  @override
  String toString() {
    return toJson().toString();
  }
}
