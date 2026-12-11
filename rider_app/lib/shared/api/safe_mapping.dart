import 'package:flutter/foundation.dart';
import 'package:jivo_core/jivo_core.dart';

/// The generated enum value whose wire string is [wire]. A value the
/// generated client does not have (an app/contract version mismatch)
/// becomes jivo_core's [ApiError] (`unknown`: "Something went wrong"),
/// never a `StateError` from a bare `firstWhere`.
T wireEnumOf<T>(
  Iterable<T> values,
  String wire, {
  required String Function(T value) wireOf,
}) {
  for (final value in values) {
    if (wireOf(value) == wire) return value;
  }
  throw ApiError(code: ApiErrorCode.unknown, rawCode: 'UNKNOWN_ENUM:$wire');
}

/// Maps server list rows, skipping a row whose mapping throws (a value
/// this version cannot read), so one bad row never blanks a whole screen.
/// Skipped rows are logged without their content.
List<R> mapRows<T, R>(
  Iterable<T> rows,
  R Function(T row) map, {
  String label = 'row',
}) {
  final out = <R>[];
  for (final row in rows) {
    try {
      out.add(map(row));
    } on Object catch (error) {
      debugPrint('Skipped a $label the app cannot read: ${error.runtimeType}');
    }
  }
  return out;
}
