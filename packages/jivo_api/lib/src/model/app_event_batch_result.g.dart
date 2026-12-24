// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'app_event_batch_result.dart';

// **************************************************************************
// CopyWithGenerator
// **************************************************************************

abstract class _$AppEventBatchResultCWProxy {
  AppEventBatchResult accepted(int accepted);

  AppEventBatchResult skipped(int skipped);

  /// This function **does support** nullification of nullable fields. All `null` values passed to `non-nullable` fields will be ignored. You can also use `AppEventBatchResult(...).copyWith.fieldName(...)` to override fields one at a time with nullification support.
  ///
  /// Usage
  /// ```dart
  /// AppEventBatchResult(...).copyWith(id: 12, name: "My name")
  /// ````
  AppEventBatchResult call({int accepted, int skipped});
}

/// Proxy class for `copyWith` functionality. This is a callable class and can be used as follows: `instanceOfAppEventBatchResult.copyWith(...)`. Additionally contains functions for specific fields e.g. `instanceOfAppEventBatchResult.copyWith.fieldName(...)`
class _$AppEventBatchResultCWProxyImpl implements _$AppEventBatchResultCWProxy {
  const _$AppEventBatchResultCWProxyImpl(this._value);

  final AppEventBatchResult _value;

  @override
  AppEventBatchResult accepted(int accepted) => this(accepted: accepted);

  @override
  AppEventBatchResult skipped(int skipped) => this(skipped: skipped);

  @override
  /// This function **does support** nullification of nullable fields. All `null` values passed to `non-nullable` fields will be ignored. You can also use `AppEventBatchResult(...).copyWith.fieldName(...)` to override fields one at a time with nullification support.
  ///
  /// Usage
  /// ```dart
  /// AppEventBatchResult(...).copyWith(id: 12, name: "My name")
  /// ````
  AppEventBatchResult call({
    Object? accepted = const $CopyWithPlaceholder(),
    Object? skipped = const $CopyWithPlaceholder(),
  }) {
    return AppEventBatchResult(
      accepted: accepted == const $CopyWithPlaceholder()
          ? _value.accepted
          // ignore: cast_nullable_to_non_nullable
          : accepted as int,
      skipped: skipped == const $CopyWithPlaceholder()
          ? _value.skipped
          // ignore: cast_nullable_to_non_nullable
          : skipped as int,
    );
  }
}

extension $AppEventBatchResultCopyWith on AppEventBatchResult {
  /// Returns a callable class that can be used as follows: `instanceOfAppEventBatchResult.copyWith(...)` or like so:`instanceOfAppEventBatchResult.copyWith.fieldName(...)`.
  // ignore: library_private_types_in_public_api
  _$AppEventBatchResultCWProxy get copyWith =>
      _$AppEventBatchResultCWProxyImpl(this);
}

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

AppEventBatchResult _$AppEventBatchResultFromJson(Map<String, dynamic> json) =>
    $checkedCreate('AppEventBatchResult', json, ($checkedConvert) {
      $checkKeys(json, requiredKeys: const ['accepted', 'skipped']);
      final val = AppEventBatchResult(
        accepted: $checkedConvert('accepted', (v) => (v as num).toInt()),
        skipped: $checkedConvert('skipped', (v) => (v as num).toInt()),
      );
      return val;
    });

Map<String, dynamic> _$AppEventBatchResultToJson(
  AppEventBatchResult instance,
) => <String, dynamic>{
  'accepted': instance.accepted,
  'skipped': instance.skipped,
};
