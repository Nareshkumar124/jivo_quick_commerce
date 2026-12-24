// ignore_for_file: type=lint, unused_import, duplicate_ignore
//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:copy_with_extension/copy_with_extension.dart';
import 'package:json_annotation/json_annotation.dart';

part 'app_event_batch_result.g.dart';

@CopyWith()
@JsonSerializable(
  checked: true,
  createToJson: true,
  disallowUnrecognizedKeys: false,
  explicitToJson: true,
)
class AppEventBatchResult {
  /// Returns a new [AppEventBatchResult] instance.
  AppEventBatchResult({required this.accepted, required this.skipped});

  /// Events stored.
  @JsonKey(name: r'accepted', required: true, includeIfNull: false)
  final int accepted;

  /// Events with an unknown name (not stored).
  @JsonKey(name: r'skipped', required: true, includeIfNull: false)
  final int skipped;

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is AppEventBatchResult &&
          other.accepted == accepted &&
          other.skipped == skipped;

  @override
  int get hashCode => accepted.hashCode + skipped.hashCode;

  factory AppEventBatchResult.fromJson(Map<String, dynamic> json) =>
      _$AppEventBatchResultFromJson(json);

  Map<String, dynamic> toJson() => _$AppEventBatchResultToJson(this);

  @override
  String toString() {
    return toJson().toString();
  }
}
