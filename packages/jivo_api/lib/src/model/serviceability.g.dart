// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'serviceability.dart';

// **************************************************************************
// CopyWithGenerator
// **************************************************************************

abstract class _$ServiceabilityCWProxy {
  Serviceability serviceable(bool serviceable);

  Serviceability store(StoreStatus? store);

  Serviceability etaMinutes(int? etaMinutes);

  Serviceability deliveryPromiseMinutes(int? deliveryPromiseMinutes);

  Serviceability deliveryPromiseText(String? deliveryPromiseText);

  Serviceability message(String? message);

  /// This function **does support** nullification of nullable fields. All `null` values passed to `non-nullable` fields will be ignored. You can also use `Serviceability(...).copyWith.fieldName(...)` to override fields one at a time with nullification support.
  ///
  /// Usage
  /// ```dart
  /// Serviceability(...).copyWith(id: 12, name: "My name")
  /// ````
  Serviceability call({
    bool serviceable,
    StoreStatus? store,
    int? etaMinutes,
    int? deliveryPromiseMinutes,
    String? deliveryPromiseText,
    String? message,
  });
}

/// Proxy class for `copyWith` functionality. This is a callable class and can be used as follows: `instanceOfServiceability.copyWith(...)`. Additionally contains functions for specific fields e.g. `instanceOfServiceability.copyWith.fieldName(...)`
class _$ServiceabilityCWProxyImpl implements _$ServiceabilityCWProxy {
  const _$ServiceabilityCWProxyImpl(this._value);

  final Serviceability _value;

  @override
  Serviceability serviceable(bool serviceable) =>
      this(serviceable: serviceable);

  @override
  Serviceability store(StoreStatus? store) => this(store: store);

  @override
  Serviceability etaMinutes(int? etaMinutes) => this(etaMinutes: etaMinutes);

  @override
  Serviceability deliveryPromiseMinutes(int? deliveryPromiseMinutes) =>
      this(deliveryPromiseMinutes: deliveryPromiseMinutes);

  @override
  Serviceability deliveryPromiseText(String? deliveryPromiseText) =>
      this(deliveryPromiseText: deliveryPromiseText);

  @override
  Serviceability message(String? message) => this(message: message);

  @override
  /// This function **does support** nullification of nullable fields. All `null` values passed to `non-nullable` fields will be ignored. You can also use `Serviceability(...).copyWith.fieldName(...)` to override fields one at a time with nullification support.
  ///
  /// Usage
  /// ```dart
  /// Serviceability(...).copyWith(id: 12, name: "My name")
  /// ````
  Serviceability call({
    Object? serviceable = const $CopyWithPlaceholder(),
    Object? store = const $CopyWithPlaceholder(),
    Object? etaMinutes = const $CopyWithPlaceholder(),
    Object? deliveryPromiseMinutes = const $CopyWithPlaceholder(),
    Object? deliveryPromiseText = const $CopyWithPlaceholder(),
    Object? message = const $CopyWithPlaceholder(),
  }) {
    return Serviceability(
      serviceable: serviceable == const $CopyWithPlaceholder()
          ? _value.serviceable
          // ignore: cast_nullable_to_non_nullable
          : serviceable as bool,
      store: store == const $CopyWithPlaceholder()
          ? _value.store
          // ignore: cast_nullable_to_non_nullable
          : store as StoreStatus?,
      etaMinutes: etaMinutes == const $CopyWithPlaceholder()
          ? _value.etaMinutes
          // ignore: cast_nullable_to_non_nullable
          : etaMinutes as int?,
      deliveryPromiseMinutes:
          deliveryPromiseMinutes == const $CopyWithPlaceholder()
          ? _value.deliveryPromiseMinutes
          // ignore: cast_nullable_to_non_nullable
          : deliveryPromiseMinutes as int?,
      deliveryPromiseText: deliveryPromiseText == const $CopyWithPlaceholder()
          ? _value.deliveryPromiseText
          // ignore: cast_nullable_to_non_nullable
          : deliveryPromiseText as String?,
      message: message == const $CopyWithPlaceholder()
          ? _value.message
          // ignore: cast_nullable_to_non_nullable
          : message as String?,
    );
  }
}

extension $ServiceabilityCopyWith on Serviceability {
  /// Returns a callable class that can be used as follows: `instanceOfServiceability.copyWith(...)` or like so:`instanceOfServiceability.copyWith.fieldName(...)`.
  // ignore: library_private_types_in_public_api
  _$ServiceabilityCWProxy get copyWith => _$ServiceabilityCWProxyImpl(this);
}

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

Serviceability _$ServiceabilityFromJson(
  Map<String, dynamic> json,
) => $checkedCreate(
  'Serviceability',
  json,
  ($checkedConvert) {
    $checkKeys(
      json,
      requiredKeys: const [
        'serviceable',
        'store',
        'eta_minutes',
        'delivery_promise_minutes',
        'delivery_promise_text',
        'message',
      ],
    );
    final val = Serviceability(
      serviceable: $checkedConvert('serviceable', (v) => v as bool),
      store: $checkedConvert(
        'store',
        (v) =>
            v == null ? null : StoreStatus.fromJson(v as Map<String, dynamic>),
      ),
      etaMinutes: $checkedConvert('eta_minutes', (v) => (v as num?)?.toInt()),
      deliveryPromiseMinutes: $checkedConvert(
        'delivery_promise_minutes',
        (v) => (v as num?)?.toInt(),
      ),
      deliveryPromiseText: $checkedConvert(
        'delivery_promise_text',
        (v) => v as String?,
      ),
      message: $checkedConvert('message', (v) => v as String?),
    );
    return val;
  },
  fieldKeyMap: const {
    'etaMinutes': 'eta_minutes',
    'deliveryPromiseMinutes': 'delivery_promise_minutes',
    'deliveryPromiseText': 'delivery_promise_text',
  },
);

Map<String, dynamic> _$ServiceabilityToJson(Serviceability instance) =>
    <String, dynamic>{
      'serviceable': instance.serviceable,
      'store': instance.store?.toJson(),
      'eta_minutes': instance.etaMinutes,
      'delivery_promise_minutes': instance.deliveryPromiseMinutes,
      'delivery_promise_text': instance.deliveryPromiseText,
      'message': instance.message,
    };
