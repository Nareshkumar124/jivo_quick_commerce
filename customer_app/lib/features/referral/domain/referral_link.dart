/// Referral share links (2026-12-17, `06 §2.1` "Share link"): reading a
/// friend's code from the link `https://quick.jivo.in/r/<CODE>`, from the
/// Play install referrer `jivo_ref=<CODE>`, or from the clipboard.
///
/// Only the shape is checked here, like the server's link page: whether the
/// code exists is the apply endpoint's answer.
library;

/// The install-referrer key the server's `/r/<code>` page sends to the Play
/// Store (`apps/referrals/links.py`, `REFERRER_KEY`).
const referralReferrerKey = 'jivo_ref';

/// The server's code shape (`CODE_SHAPE`, `^[A-Z0-9]{4,12}$`).
final _codeShape = RegExp(r'^[A-Z0-9]{4,12}$');

/// What a pasted code must look like before "Paste code" fills it in:
/// stricter than [_codeShape] (codes are 6 characters today), so random
/// copied words are not taken for a code.
final _pasteShape = RegExp(r'^[A-Z0-9]{6,12}$');

/// What the customer typed or a link carried, without spaces, in capitals
/// (the server's `normalise_code`).
String normaliseReferralCode(String raw) =>
    raw.replaceAll(RegExp(r'\s+'), '').toUpperCase();

/// [raw] as a code, or null when it does not look like one.
String? cleanReferralCode(String? raw) {
  if (raw == null) return null;
  final code = normaliseReferralCode(raw);
  return _codeShape.hasMatch(code) ? code : null;
}

/// The code in a referral link's path `/r/<CODE>` (with or without a
/// trailing slash, any host: only verified App Links / Universal Links of
/// our own domains reach the app), or null for any other path.
String? referralCodeFromLink(Uri uri) {
  final segments = uri.pathSegments.where((s) => s.isNotEmpty).toList();
  if (segments.length != 2 || segments.first != 'r') return null;
  return cleanReferralCode(segments.last);
}

/// The code in the Play install referrer, e.g. `jivo_ref=K7M2PQ` or
/// `utm_source=x&jivo_ref=K7M2PQ`. Play normally hands the referrer over
/// decoded once; a still-encoded `jivo_ref%3DK7M2PQ` is accepted too.
/// Null for an organic install (`utm_source=google-play&utm_medium=organic`)
/// or a malformed code.
String? referralCodeFromInstallReferrer(String? referrer) {
  if (referrer == null) return null;
  var text = referrer.trim();
  if (text.isEmpty) return null;
  if (!text.contains('=') && text.contains('%')) {
    try {
      text = Uri.decodeComponent(text);
    } on ArgumentError {
      return null;
    }
  }
  final Map<String, String> params;
  try {
    params = Uri.splitQueryString(text);
  } on ArgumentError {
    return null;
  } on FormatException {
    return null;
  }
  return cleanReferralCode(params[referralReferrerKey]);
}

/// The clipboard text as a code for "Paste code", or null when it does not
/// look like one: 6 to 12 of A-Z and 0-9 after trimming and upper-casing
/// (spaces inside mean a sentence, not a code).
String? referralCodeFromClipboard(String? text) {
  if (text == null) return null;
  final code = text.trim().toUpperCase();
  return _pasteShape.hasMatch(code) ? code : null;
}
