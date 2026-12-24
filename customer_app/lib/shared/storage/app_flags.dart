import 'package:jivo_core/jivo_core.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Small non-secret flags kept in shared preferences.
class AppFlags {
  AppFlags(this._prefs);

  final SharedPreferences _prefs;

  static const onboardingSeenKey = 'onboarding_seen';
  static const installedKey = 'installed';

  bool get onboardingSeen => _prefs.getBool(onboardingSeenKey) ?? false;

  Future<void> markOnboardingSeen() => _prefs.setBool(onboardingSeenKey, true);

  /// The "Have a referral code?" card at checkout was closed by [userId].
  static String referralPromptDismissedKey(int userId) =>
      'referral_prompt_dismissed_$userId';

  bool referralPromptDismissed(int userId) =>
      _prefs.getBool(referralPromptDismissedKey(userId)) ?? false;

  Future<void> dismissReferralPrompt(int userId) =>
      _prefs.setBool(referralPromptDismissedKey(userId), true);

  /// A friend's code from a referral link or the Play install referrer,
  /// waiting to be applied after sign-in (cleared once it was tried).
  static const pendingReferralCodeKey = 'pending_referral_code';

  /// The Play install referrer was read on this install (read once).
  static const installReferrerCheckedKey = 'install_referrer_checked';

  /// Failed reads of the install referrer (Play unavailable or slow); it is
  /// tried again on the next starts, at most [maxInstallReferrerAttempts].
  static const installReferrerAttemptsKey = 'install_referrer_attempts';
  static const maxInstallReferrerAttempts = 3;

  String? get pendingReferralCode => _prefs.getString(pendingReferralCodeKey);

  Future<void> setPendingReferralCode(String code) =>
      _prefs.setString(pendingReferralCodeKey, code);

  Future<void> clearPendingReferralCode() =>
      _prefs.remove(pendingReferralCodeKey);

  /// True once the referrer was read, or after too many failed reads.
  bool get installReferrerDone =>
      (_prefs.getBool(installReferrerCheckedKey) ?? false) ||
      (_prefs.getInt(installReferrerAttemptsKey) ?? 0) >=
          maxInstallReferrerAttempts;

  Future<void> markInstallReferrerChecked() =>
      _prefs.setBool(installReferrerCheckedKey, true);

  Future<void> countInstallReferrerAttempt() => _prefs.setInt(
    installReferrerAttemptsKey,
    (_prefs.getInt(installReferrerAttemptsKey) ?? 0) + 1,
  );

  /// The notification permission was asked at [moment] (`signIn`,
  /// `firstOrder`) on this install; each moment asks at most once.
  static String pushPermissionAskedKey(String moment) =>
      'push_permission_asked_$moment';

  bool pushPermissionAsked(String moment) =>
      _prefs.getBool(pushPermissionAskedKey(moment)) ?? false;

  Future<void> markPushPermissionAsked(String moment) =>
      _prefs.setBool(pushPermissionAskedKey(moment), true);

  /// The random per-install id sent with app usage events (`06 §2.7a`).
  /// Never a hardware, advertising or phone id; a reinstall gets a new one
  /// (shared preferences don't survive uninstalling).
  static const analyticsDeviceIdKey = 'analytics_device_id';

  /// The kept device id, or a new one from [create] (kept from now on).
  String analyticsDeviceId(String Function() create) {
    final kept = _prefs.getString(analyticsDeviceIdKey);
    if (kept != null && _deviceIdPattern.hasMatch(kept)) return kept;
    final id = create();
    // Kept in memory by the caller too: a failed write only means a new id
    // on the next start.
    _prefs.setString(analyticsDeviceIdKey, id).ignore();
    return id;
  }

  static final _deviceIdPattern = RegExp(r'^[A-Za-z0-9._:-]{8,64}$');
}

/// Signs out a session left over from a previous install.
///
/// The iOS Keychain survives uninstalling the app, but shared preferences
/// don't: on the first run after (re)installing, stored tokens belong to an
/// old install and are cleared. Call before `SessionManager.restore()`.
Future<void> clearStaleSessionOnFreshInstall(
  SharedPreferences prefs,
  TokenStore store,
) async {
  if (prefs.getBool(AppFlags.installedKey) ?? false) return;
  try {
    await store.clear();
  } catch (_) {
    // Nothing to clear, or the store is unreadable: restore() handles it.
  }
  await prefs.setBool(AppFlags.installedKey, true);
}
