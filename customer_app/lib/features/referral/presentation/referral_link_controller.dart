import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:jivo_core/jivo_core.dart';

import '../../../app/launch_state.dart';
import '../../../app/providers.dart';
import '../../../app/repositories.dart';
import '../data/install_referrer.dart';
import '../domain/referral.dart';
import '../domain/referral_link.dart';
import 'referral_controller.dart';

/// Where a friend's code came from (analytics only).
enum ReferralLinkSource { link, installReferrer }

/// The friend's code from a referral link (`/r/<CODE>`, App Links /
/// Universal Links) or the Play install referrer (`jivo_ref=<CODE>`),
/// kept in shared preferences until it was tried after sign-in. Null when
/// there is none.
class PendingReferralCode extends Notifier<String?> {
  @override
  String? build() {
    try {
      return ref.read(appFlagsProvider).pendingReferralCode;
    } catch (_) {
      return null; // No preferences (screens pumped alone in tests).
    }
  }

  /// Keeps [code] (already shaped by `referral_link.dart`). A link the
  /// customer tapped replaces an earlier code; the install referrer
  /// ([keepExisting]) never replaces one.
  Future<void> capture(String code, {bool keepExisting = false}) async {
    if (keepExisting && state != null) return;
    if (state == code) return;
    state = code;
    try {
      await ref.read(appFlagsProvider).setPendingReferralCode(code);
    } catch (_) {
      // Kept for this run anyway.
    }
  }

  /// The code was tried (applied, refused, or not needed): never again.
  Future<void> clear() async {
    if (state == null) return;
    state = null;
    try {
      await ref.read(appFlagsProvider).clearPendingReferralCode();
    } catch (_) {
      // Gone for this run; tried again (and refused quietly) next start.
    }
  }
}

final pendingReferralCodeProvider =
    NotifierProvider<PendingReferralCode, String?>(PendingReferralCode.new);

/// A message about a link's code, shown once by the app root.
@immutable
sealed class ReferralLinkNotice {
  const ReferralLinkNotice(this.code);

  final String code;
}

/// The code was applied; [info] is the server's updated referral screen.
class ReferralLinkApplied extends ReferralLinkNotice {
  const ReferralLinkApplied(super.code, this.info);

  final ReferralInfo info;
}

/// The server does not know the code (`REFERRAL_CODE_INVALID`).
class ReferralLinkInvalid extends ReferralLinkNotice {
  const ReferralLinkInvalid(super.code);
}

class ReferralLinkNoticeController extends Notifier<ReferralLinkNotice?> {
  @override
  ReferralLinkNotice? build() => null;

  void show(ReferralLinkNotice notice) => state = notice;

  /// The root showed it.
  void consume() => state = null;
}

final referralLinkNoticeProvider =
    NotifierProvider<ReferralLinkNoticeController, ReferralLinkNotice?>(
      ReferralLinkNoticeController.new,
    );

/// The Play install referrer, read once per install (Android only).
final installReferrerSourceProvider = Provider<InstallReferrerSource>(
  (ref) => const PlayInstallReferrerSource(),
);

/// Applies a friend's code from a referral link once the customer is in the
/// app (signed in, profile complete):
///
/// 1. Android, first start after install: reads the Play install referrer
///    once and keeps its `jivo_ref` code ([readInstallReferrer]).
/// 2. A tapped link `/r/<CODE>` keeps its code (the router calls
///    [PendingReferralCode.capture]).
/// 3. In the app: loads `GET /account/referral/`. When a code can still be
///    entered (`can_apply_code`) and it is not the customer's own, sends
///    `POST /account/referral/apply/` once and shows "Code … added".
///    Otherwise (already referred, ordered before, program off, own code)
///    the code is dropped without a word.
///
/// Never applies twice: a code is dropped after the server's answer, and
/// each user gets at most one try per app run (a network error keeps the
/// code for the next start). Refusals other than an unknown code are
/// silent.
class ReferralLinkCoordinator {
  ReferralLinkCoordinator(this._ref);

  final Ref _ref;
  bool _busy = false;
  int? _triedUserId;
  String? _triedCode;

  bool get _inApp {
    final launch = _ref.read(launchStateProvider);
    return launch.ready &&
        _ref.read(sessionProvider).status == SessionStatus.signedIn &&
        launch.profileComplete == true &&
        launch.user != null;
  }

  /// Reads the Play install referrer once per install and keeps its code
  /// (never over a code from a link). A failed read is retried on the next
  /// starts, a few times at most.
  Future<void> readInstallReferrer() async {
    final flags = _ref.read(appFlagsProvider);
    if (flags.installReferrerDone) return;
    final String? referrer;
    try {
      referrer = await _ref
          .read(installReferrerSourceProvider)
          .read()
          .timeout(const Duration(seconds: 15));
    } catch (_) {
      // Play not reachable, sideloaded build, or timed out.
      try {
        await flags.countInstallReferrerAttempt();
      } catch (_) {}
      return;
    }
    try {
      await flags.markInstallReferrerChecked();
    } catch (_) {}
    final code = referralCodeFromInstallReferrer(referrer);
    if (code == null) return;
    await _ref
        .read(pendingReferralCodeProvider.notifier)
        .capture(code, keepExisting: true);
    _logEvent('referral_link_received', ReferralLinkSource.installReferrer);
  }

  /// Tries the kept code when the customer is in the app; does nothing
  /// otherwise (called again on every sign-in and launch change).
  Future<void> maybeApply() async {
    if (_busy) return;
    final code = _ref.read(pendingReferralCodeProvider);
    if (code == null || !_inApp) return;
    final userId = _ref.read(signedInUserIdProvider);
    if (userId == null) return;
    if (_triedUserId == userId && _triedCode == code) return;
    _busy = true;
    _triedUserId = userId;
    _triedCode = code;
    try {
      await _apply(code, userId);
    } finally {
      _busy = false;
    }
  }

  Future<void> _apply(String code, int userId) async {
    final repository = _ref.read(referralRepositoryProvider);
    final pending = _ref.read(pendingReferralCodeProvider.notifier);
    final ReferralInfo info;
    try {
      info = await repository.fetch();
    } catch (_) {
      return; // Kept: tried again on the next start.
    }
    if (_ref.read(signedInUserIdProvider) != userId) return;
    if (!info.isEnabled || !info.canApplyCode || info.code == code) {
      // Already referred, ordered before, program off, or their own code.
      await pending.clear();
      return;
    }
    final ReferralInfo applied;
    try {
      applied = await repository.apply(code);
    } on ApiError catch (error) {
      if (_isFinal(error)) {
        await pending.clear();
        if (error.code == ApiErrorCode.referralCodeInvalid) {
          _ref
              .read(referralLinkNoticeProvider.notifier)
              .show(ReferralLinkInvalid(code));
        }
      }
      return;
    } catch (_) {
      return;
    }
    await pending.clear();
    if (_ref.exists(referralProvider(userId))) {
      _ref.read(referralProvider(userId).notifier).replace(applied);
    }
    if (_ref.read(signedInUserIdProvider) == userId) {
      _ref
          .read(referralLinkNoticeProvider.notifier)
          .show(ReferralLinkApplied(code, applied));
    }
    _logEvent('referral_code_applied', ReferralLinkSource.link);
  }

  /// The server's answer about this code (refused or malformed): drop it.
  /// Network errors, 429 and 5xx keep it for a later start.
  static bool _isFinal(ApiError error) => switch (error.code) {
    ApiErrorCode.referralCodeInvalid ||
    ApiErrorCode.referralSelf ||
    ApiErrorCode.referralAlreadyApplied ||
    ApiErrorCode.referralNotEligible => true,
    _ => error.statusCode == 400 || error.statusCode == 422,
  };

  void _logEvent(String name, ReferralLinkSource source) {
    // Best effort: analytics never holds up the referral.
    unawaited(
      _ref
          .read(analyticsProvider)
          .logEvent(name, parameters: {'source': source.name})
          .catchError((Object _) {}),
    );
  }
}

/// The running [ReferralLinkCoordinator] (watched by the app root): reads
/// the install referrer at start, and tries the kept code on every sign-in
/// and launch change.
final referralLinkCoordinatorProvider = Provider<ReferralLinkCoordinator>((
  ref,
) {
  final coordinator = ReferralLinkCoordinator(ref);
  final launch = ref.watch(launchStateProvider);
  final session = ref.watch(sessionProvider);
  void kick() => unawaited(coordinator.maybeApply());
  launch.addListener(kick);
  session.addListener(kick);
  ref.onDispose(() {
    launch.removeListener(kick);
    session.removeListener(kick);
  });
  ref.listen(pendingReferralCodeProvider, (_, _) => kick());
  // After the first frame: never a provider change while the tree builds.
  Future<void>.delayed(Duration.zero, () async {
    if (!ref.mounted) return;
    await coordinator.readInstallReferrer();
    if (ref.mounted) kick();
  });
  return coordinator;
});
