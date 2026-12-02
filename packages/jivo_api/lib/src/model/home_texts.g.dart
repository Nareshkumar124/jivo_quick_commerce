// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'home_texts.dart';

// **************************************************************************
// CopyWithGenerator
// **************************************************************************

abstract class _$HomeTextsCWProxy {
  HomeTexts headline(String? headline);

  HomeTexts searchHint(String? searchHint);

  HomeTexts referEyebrow(String? referEyebrow);

  HomeTexts referTitle(String? referTitle);

  HomeTexts referSubtitle(String? referSubtitle);

  HomeTexts referButton(String? referButton);

  HomeTexts yourUsualLabel(String? yourUsualLabel);

  HomeTexts allProductsTitle(String? allProductsTitle);

  HomeTexts trustDelivery(String? trustDelivery);

  HomeTexts trustTracking(String? trustTracking);

  HomeTexts trustCod(String? trustCod);

  /// This function **does support** nullification of nullable fields. All `null` values passed to `non-nullable` fields will be ignored. You can also use `HomeTexts(...).copyWith.fieldName(...)` to override fields one at a time with nullification support.
  ///
  /// Usage
  /// ```dart
  /// HomeTexts(...).copyWith(id: 12, name: "My name")
  /// ````
  HomeTexts call({
    String? headline,
    String? searchHint,
    String? referEyebrow,
    String? referTitle,
    String? referSubtitle,
    String? referButton,
    String? yourUsualLabel,
    String? allProductsTitle,
    String? trustDelivery,
    String? trustTracking,
    String? trustCod,
  });
}

/// Proxy class for `copyWith` functionality. This is a callable class and can be used as follows: `instanceOfHomeTexts.copyWith(...)`. Additionally contains functions for specific fields e.g. `instanceOfHomeTexts.copyWith.fieldName(...)`
class _$HomeTextsCWProxyImpl implements _$HomeTextsCWProxy {
  const _$HomeTextsCWProxyImpl(this._value);

  final HomeTexts _value;

  @override
  HomeTexts headline(String? headline) => this(headline: headline);

  @override
  HomeTexts searchHint(String? searchHint) => this(searchHint: searchHint);

  @override
  HomeTexts referEyebrow(String? referEyebrow) =>
      this(referEyebrow: referEyebrow);

  @override
  HomeTexts referTitle(String? referTitle) => this(referTitle: referTitle);

  @override
  HomeTexts referSubtitle(String? referSubtitle) =>
      this(referSubtitle: referSubtitle);

  @override
  HomeTexts referButton(String? referButton) => this(referButton: referButton);

  @override
  HomeTexts yourUsualLabel(String? yourUsualLabel) =>
      this(yourUsualLabel: yourUsualLabel);

  @override
  HomeTexts allProductsTitle(String? allProductsTitle) =>
      this(allProductsTitle: allProductsTitle);

  @override
  HomeTexts trustDelivery(String? trustDelivery) =>
      this(trustDelivery: trustDelivery);

  @override
  HomeTexts trustTracking(String? trustTracking) =>
      this(trustTracking: trustTracking);

  @override
  HomeTexts trustCod(String? trustCod) => this(trustCod: trustCod);

  @override
  /// This function **does support** nullification of nullable fields. All `null` values passed to `non-nullable` fields will be ignored. You can also use `HomeTexts(...).copyWith.fieldName(...)` to override fields one at a time with nullification support.
  ///
  /// Usage
  /// ```dart
  /// HomeTexts(...).copyWith(id: 12, name: "My name")
  /// ````
  HomeTexts call({
    Object? headline = const $CopyWithPlaceholder(),
    Object? searchHint = const $CopyWithPlaceholder(),
    Object? referEyebrow = const $CopyWithPlaceholder(),
    Object? referTitle = const $CopyWithPlaceholder(),
    Object? referSubtitle = const $CopyWithPlaceholder(),
    Object? referButton = const $CopyWithPlaceholder(),
    Object? yourUsualLabel = const $CopyWithPlaceholder(),
    Object? allProductsTitle = const $CopyWithPlaceholder(),
    Object? trustDelivery = const $CopyWithPlaceholder(),
    Object? trustTracking = const $CopyWithPlaceholder(),
    Object? trustCod = const $CopyWithPlaceholder(),
  }) {
    return HomeTexts(
      headline: headline == const $CopyWithPlaceholder()
          ? _value.headline
          // ignore: cast_nullable_to_non_nullable
          : headline as String?,
      searchHint: searchHint == const $CopyWithPlaceholder()
          ? _value.searchHint
          // ignore: cast_nullable_to_non_nullable
          : searchHint as String?,
      referEyebrow: referEyebrow == const $CopyWithPlaceholder()
          ? _value.referEyebrow
          // ignore: cast_nullable_to_non_nullable
          : referEyebrow as String?,
      referTitle: referTitle == const $CopyWithPlaceholder()
          ? _value.referTitle
          // ignore: cast_nullable_to_non_nullable
          : referTitle as String?,
      referSubtitle: referSubtitle == const $CopyWithPlaceholder()
          ? _value.referSubtitle
          // ignore: cast_nullable_to_non_nullable
          : referSubtitle as String?,
      referButton: referButton == const $CopyWithPlaceholder()
          ? _value.referButton
          // ignore: cast_nullable_to_non_nullable
          : referButton as String?,
      yourUsualLabel: yourUsualLabel == const $CopyWithPlaceholder()
          ? _value.yourUsualLabel
          // ignore: cast_nullable_to_non_nullable
          : yourUsualLabel as String?,
      allProductsTitle: allProductsTitle == const $CopyWithPlaceholder()
          ? _value.allProductsTitle
          // ignore: cast_nullable_to_non_nullable
          : allProductsTitle as String?,
      trustDelivery: trustDelivery == const $CopyWithPlaceholder()
          ? _value.trustDelivery
          // ignore: cast_nullable_to_non_nullable
          : trustDelivery as String?,
      trustTracking: trustTracking == const $CopyWithPlaceholder()
          ? _value.trustTracking
          // ignore: cast_nullable_to_non_nullable
          : trustTracking as String?,
      trustCod: trustCod == const $CopyWithPlaceholder()
          ? _value.trustCod
          // ignore: cast_nullable_to_non_nullable
          : trustCod as String?,
    );
  }
}

extension $HomeTextsCopyWith on HomeTexts {
  /// Returns a callable class that can be used as follows: `instanceOfHomeTexts.copyWith(...)` or like so:`instanceOfHomeTexts.copyWith.fieldName(...)`.
  // ignore: library_private_types_in_public_api
  _$HomeTextsCWProxy get copyWith => _$HomeTextsCWProxyImpl(this);
}

// **************************************************************************
// JsonSerializableGenerator
// **************************************************************************

HomeTexts _$HomeTextsFromJson(Map<String, dynamic> json) => $checkedCreate(
  'HomeTexts',
  json,
  ($checkedConvert) {
    $checkKeys(
      json,
      requiredKeys: const [
        'headline',
        'search_hint',
        'refer_eyebrow',
        'refer_title',
        'refer_subtitle',
        'refer_button',
        'your_usual_label',
        'all_products_title',
        'trust_delivery',
        'trust_tracking',
        'trust_cod',
      ],
    );
    final val = HomeTexts(
      headline: $checkedConvert('headline', (v) => v as String?),
      searchHint: $checkedConvert('search_hint', (v) => v as String?),
      referEyebrow: $checkedConvert('refer_eyebrow', (v) => v as String?),
      referTitle: $checkedConvert('refer_title', (v) => v as String?),
      referSubtitle: $checkedConvert('refer_subtitle', (v) => v as String?),
      referButton: $checkedConvert('refer_button', (v) => v as String?),
      yourUsualLabel: $checkedConvert('your_usual_label', (v) => v as String?),
      allProductsTitle: $checkedConvert(
        'all_products_title',
        (v) => v as String?,
      ),
      trustDelivery: $checkedConvert('trust_delivery', (v) => v as String?),
      trustTracking: $checkedConvert('trust_tracking', (v) => v as String?),
      trustCod: $checkedConvert('trust_cod', (v) => v as String?),
    );
    return val;
  },
  fieldKeyMap: const {
    'searchHint': 'search_hint',
    'referEyebrow': 'refer_eyebrow',
    'referTitle': 'refer_title',
    'referSubtitle': 'refer_subtitle',
    'referButton': 'refer_button',
    'yourUsualLabel': 'your_usual_label',
    'allProductsTitle': 'all_products_title',
    'trustDelivery': 'trust_delivery',
    'trustTracking': 'trust_tracking',
    'trustCod': 'trust_cod',
  },
);

Map<String, dynamic> _$HomeTextsToJson(HomeTexts instance) => <String, dynamic>{
  'headline': instance.headline,
  'search_hint': instance.searchHint,
  'refer_eyebrow': instance.referEyebrow,
  'refer_title': instance.referTitle,
  'refer_subtitle': instance.referSubtitle,
  'refer_button': instance.referButton,
  'your_usual_label': instance.yourUsualLabel,
  'all_products_title': instance.allProductsTitle,
  'trust_delivery': instance.trustDelivery,
  'trust_tracking': instance.trustTracking,
  'trust_cod': instance.trustCod,
};
