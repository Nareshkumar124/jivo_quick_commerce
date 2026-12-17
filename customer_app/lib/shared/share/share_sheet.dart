import 'dart:ui' show Rect;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:share_plus/share_plus.dart';

/// The phone's share sheet (WhatsApp, SMS, email, ...).
abstract interface class ShareSheet {
  /// Opens the sheet with [text]. [origin] anchors the iPad popover (the
  /// tapped button). Throws when the platform has no share sheet.
  Future<void> share(String text, {String? subject, Rect? origin});
}

/// `share_plus`.
class SystemShareSheet implements ShareSheet {
  const SystemShareSheet();

  @override
  Future<void> share(String text, {String? subject, Rect? origin}) async {
    // The result (shared / dismissed / unknown) is not needed.
    await SharePlus.instance.share(
      ShareParams(text: text, subject: subject, sharePositionOrigin: origin),
    );
  }
}

/// Records what was shared (tests).
class FakeShareSheet implements ShareSheet {
  FakeShareSheet({this.error});

  final Object? error;
  final List<String> shared = [];

  @override
  Future<void> share(String text, {String? subject, Rect? origin}) async {
    final failure = error;
    if (failure != null) throw failure;
    shared.add(text);
  }
}

final shareSheetProvider = Provider<ShareSheet>(
  (ref) => const SystemShareSheet(),
);
