// ignore_for_file: type=lint, unused_import, duplicate_ignore
//
// AUTO-GENERATED FILE, DO NOT MODIFY!
//

// ignore_for_file: unused_element
import 'package:copy_with_extension/copy_with_extension.dart';
import 'package:json_annotation/json_annotation.dart';

part 'home_texts.g.dart';

@CopyWith()
@JsonSerializable(
  checked: true,
  createToJson: true,
  disallowUnrecognizedKeys: false,
  explicitToJson: true,
)
class HomeTexts {
  /// Returns a new [HomeTexts] instance.
  HomeTexts({
    required this.headline,

    required this.searchHint,

    required this.referEyebrow,

    required this.referTitle,

    required this.referSubtitle,

    required this.referButton,

    required this.yourUsualLabel,

    required this.allProductsTitle,

    required this.trustDelivery,

    required this.trustTracking,

    required this.trustCod,
  });

  /// Header headline (app default \"Pure water at your door\"). The app still adds \"in N mins\" from the store ETA after it. Null: use the app text.
  @JsonKey(name: r'headline', required: true, includeIfNull: true)
  final String? headline;

  /// Search bar placeholder (app default \"Search water\"). Null: use the app text.
  @JsonKey(name: r'search_hint', required: true, includeIfNull: true)
  final String? searchHint;

  /// Referral banner small label (app default \"Refer a friend\"). Null: use the app text.
  @JsonKey(name: r'refer_eyebrow', required: true, includeIfNull: true)
  final String? referEyebrow;

  /// Referral banner headline. Replaces the app text \"You both get <reward>\" when set. Null: use the app text.
  @JsonKey(name: r'refer_title', required: true, includeIfNull: true)
  final String? referTitle;

  /// Referral banner line under the headline (app default \"When your friend's first order is delivered\"). Null: use the app text.
  @JsonKey(name: r'refer_subtitle', required: true, includeIfNull: true)
  final String? referSubtitle;

  /// Referral banner button (app default \"Invite now\"). Null: use the app text.
  @JsonKey(name: r'refer_button', required: true, includeIfNull: true)
  final String? referButton;

  /// Label of the last-ordered card (app default \"Your usual\"). Null: use the app text.
  @JsonKey(name: r'your_usual_label', required: true, includeIfNull: true)
  final String? yourUsualLabel;

  /// Title of the all-products section (app default \"All products\"). Null: use the app text.
  @JsonKey(name: r'all_products_title', required: true, includeIfNull: true)
  final String? allProductsTitle;

  /// Trust strip, first item. Replaces the app text \"<N>-min delivery\" / \"Quick delivery\" when set. Null: use the app text.
  @JsonKey(name: r'trust_delivery', required: true, includeIfNull: true)
  final String? trustDelivery;

  /// Trust strip, second item (app default \"Live order tracking\"). Null: use the app text.
  @JsonKey(name: r'trust_tracking', required: true, includeIfNull: true)
  final String? trustTracking;

  /// Trust strip, third item (app default \"Cash on delivery\"). Null: use the app text.
  @JsonKey(name: r'trust_cod', required: true, includeIfNull: true)
  final String? trustCod;

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is HomeTexts &&
          other.headline == headline &&
          other.searchHint == searchHint &&
          other.referEyebrow == referEyebrow &&
          other.referTitle == referTitle &&
          other.referSubtitle == referSubtitle &&
          other.referButton == referButton &&
          other.yourUsualLabel == yourUsualLabel &&
          other.allProductsTitle == allProductsTitle &&
          other.trustDelivery == trustDelivery &&
          other.trustTracking == trustTracking &&
          other.trustCod == trustCod;

  @override
  int get hashCode =>
      (headline == null ? 0 : headline.hashCode) +
      (searchHint == null ? 0 : searchHint.hashCode) +
      (referEyebrow == null ? 0 : referEyebrow.hashCode) +
      (referTitle == null ? 0 : referTitle.hashCode) +
      (referSubtitle == null ? 0 : referSubtitle.hashCode) +
      (referButton == null ? 0 : referButton.hashCode) +
      (yourUsualLabel == null ? 0 : yourUsualLabel.hashCode) +
      (allProductsTitle == null ? 0 : allProductsTitle.hashCode) +
      (trustDelivery == null ? 0 : trustDelivery.hashCode) +
      (trustTracking == null ? 0 : trustTracking.hashCode) +
      (trustCod == null ? 0 : trustCod.hashCode);

  factory HomeTexts.fromJson(Map<String, dynamic> json) =>
      _$HomeTextsFromJson(json);

  Map<String, dynamic> toJson() => _$HomeTextsToJson(this);

  @override
  String toString() {
    return toJson().toString();
  }
}
