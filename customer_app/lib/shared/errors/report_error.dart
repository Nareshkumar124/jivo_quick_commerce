import 'package:flutter/foundation.dart';

/// Receives every non-fatal error the app handles itself (push setup, the
/// live-tracking socket, ...). One place, so Crashlytics or Sentry can be
/// plugged in later without touching the callers.
typedef ErrorReporter =
    void Function(Object error, StackTrace? stack, {String? context});

/// The active reporter. Prints in debug builds for now; replace it at startup
/// to send errors to a crash service, or in tests to capture them.
ErrorReporter errorReporter = _debugPrintReporter;

/// Reports a handled error. Never throws and never changes what the user
/// sees: it only records the problem.
void reportError(Object error, StackTrace? stack, {String? context}) {
  try {
    errorReporter(error, stack, context: context);
  } catch (_) {
    // A broken reporter must not break the caller.
  }
}

void _debugPrintReporter(Object error, StackTrace? stack, {String? context}) {
  debugPrint('${context ?? 'Error'}: $error');
}

/// Restores the default reporter (tests).
@visibleForTesting
void resetErrorReporter() => errorReporter = _debugPrintReporter;
