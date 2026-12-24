// ignore_for_file: type=lint, unused_import, duplicate_ignore
//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:jivo_api/src/model/app_event_in_request.dart';
import 'package:copy_with_extension/copy_with_extension.dart';
import 'package:json_annotation/json_annotation.dart';

part 'app_event_batch_request.g.dart';

@CopyWith()
@JsonSerializable(
  checked: true,
  createToJson: true,
  disallowUnrecognizedKeys: false,
  explicitToJson: true,
)
class AppEventBatchRequest {
  /// Returns a new [AppEventBatchRequest] instance.
  AppEventBatchRequest({required this.events});

  /// 1-50 events, oldest first.
  @JsonKey(name: r'events', required: true, includeIfNull: false)
  final List<AppEventInRequest> events;

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is AppEventBatchRequest && other.events == events;

  @override
  int get hashCode => events.hashCode;

  factory AppEventBatchRequest.fromJson(Map<String, dynamic> json) =>
      _$AppEventBatchRequestFromJson(json);

  Map<String, dynamic> toJson() => _$AppEventBatchRequestToJson(this);

  @override
  String toString() {
    return toJson().toString();
  }
}
