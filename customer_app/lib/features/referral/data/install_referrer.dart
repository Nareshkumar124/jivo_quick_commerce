import 'package:flutter/foundation.dart';
import 'package:play_install_referrer/play_install_referrer.dart';

/// Reads the Google Play install referrer (the `referrer` the server's
/// `/r/<code>` page put on the Play Store link: `jivo_ref=<CODE>`).
abstract interface class InstallReferrerSource {
  /// The raw referrer, or null where there is none (not Android, or Play
  /// gave none). Throws when Play could not answer (try again later).
  Future<String?> read();
}

/// The Play Install Referrer API (`play_install_referrer`); Android only.
class PlayInstallReferrerSource implements InstallReferrerSource {
  const PlayInstallReferrerSource();

  @override
  Future<String?> read() async {
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) {
      return null;
    }
    final details = await PlayInstallReferrer.installReferrer;
    return details.installReferrer;
  }
}

/// A fixed referrer (tests, the fake API build).
class FakeInstallReferrerSource implements InstallReferrerSource {
  FakeInstallReferrerSource([this.referrer, this.error]);

  String? referrer;
  Object? error;
  int reads = 0;

  @override
  Future<String?> read() async {
    reads++;
    final failure = error;
    if (failure != null) throw failure;
    return referrer;
  }
}
