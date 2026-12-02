import 'package:flutter/foundation.dart';

/// What the app needs from `GET /api/v1/config/app/` at start-up.
@immutable
class LaunchConfig {
  const LaunchConfig({
    required this.maintenance,
    required this.termsVersion,
    required this.policies,
    this.minSupportedVersion,
    this.latestVersion,
    this.storeUrl,
    this.maintenanceMessage,
    this.otpLength = 6,
    this.resendAfterSeconds = 30,
    this.supportPhone,
    this.supportEmail,
    this.home = const HomeCopy(),
  });

  final String? minSupportedVersion;
  final String? latestVersion;
  final Uri? storeUrl;
  final bool maintenance;
  final String? maintenanceMessage;

  /// Sent with `otp/verify` as the user's consent (DPDP).
  final String termsVersion;
  final PolicyLinks policies;
  final int otpLength;
  final int resendAfterSeconds;

  /// `support.phone`: "Contact support" calls it (`03 §2.10`).
  final String? supportPhone;

  /// `support.email`: Help's "Email us" row opens it (`03 §2.11`).
  final String? supportEmail;

  /// `home`: the Home texts set in the admin; each null field means the
  /// app's own (l10n) text.
  final HomeCopy home;
}

/// The Home texts from `config/app` (`home`). Every field is optional: null
/// (or blank from the server) means "use the app's own text". A missing
/// `home` (an older server) is all nulls.
@immutable
class HomeCopy {
  const HomeCopy({
    this.headline,
    this.searchHint,
    this.referEyebrow,
    this.referTitle,
    this.referSubtitle,
    this.referButton,
    this.yourUsualLabel,
    this.allProductsTitle,
    this.trustDelivery,
    this.trustTracking,
    this.trustCod,
  });

  /// Header headline; the app still adds "in N mins" from the store ETA.
  final String? headline;
  final String? searchHint;
  final String? referEyebrow;

  /// Replaces "You both get {reward}" when set.
  final String? referTitle;
  final String? referSubtitle;
  final String? referButton;
  final String? yourUsualLabel;
  final String? allProductsTitle;

  /// Replaces both "{N}-min delivery" and "Quick delivery" when set.
  final String? trustDelivery;
  final String? trustTracking;
  final String? trustCod;

  /// Trimmed [value], or null when it is null or blank.
  static String? clean(String? value) {
    final text = value?.trim();
    return text == null || text.isEmpty ? null : text;
  }

  @override
  bool operator ==(Object other) =>
      other is HomeCopy &&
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
  int get hashCode => Object.hash(
    headline,
    searchHint,
    referEyebrow,
    referTitle,
    referSubtitle,
    referButton,
    yourUsualLabel,
    allProductsTitle,
    trustDelivery,
    trustTracking,
    trustCod,
  );
}

@immutable
class PolicyLinks {
  const PolicyLinks({
    required this.terms,
    required this.privacy,
    required this.refund,
  });

  final Uri terms;
  final Uri privacy;
  final Uri refund;

  /// The web page for a policy slug: the `config/app` URL for terms,
  /// privacy and `refund-policy`; for the other launch pages
  /// (`delivery-policy`, `contact`, `delete-account`) the sibling of the
  /// terms URL when it is a `/legal/<slug>/` page (the server's
  /// `load_legal_pages` layout, e.g. https://quick.jivo.in/legal/terms/).
  /// Null when there is no such page.
  Uri? forSlug(String slug) {
    switch (slug) {
      case 'terms':
        return terms;
      case 'privacy':
        return privacy;
      case 'refund-policy':
        return refund;
    }
    if (!RegExp(r'^[a-z0-9-]+$').hasMatch(slug)) return null;
    final segments = terms.pathSegments.where((s) => s.isNotEmpty).toList();
    if (segments.length < 2 || segments[segments.length - 2] != 'legal') {
      return null;
    }
    return Uri(
      scheme: terms.scheme,
      host: terms.host,
      port: terms.hasPort ? terms.port : null,
      pathSegments: [...segments.take(segments.length - 1), slug, ''],
    );
  }
}
