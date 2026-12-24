import 'package:customer_app/features/analytics/data/app_event_sink.dart';
import 'package:customer_app/features/analytics/domain/funnel_event.dart';

/// Records the batches the tracker sends; never touches the network.
class RecordingEventSink implements AppEventSink {
  final List<({List<QueuedEvent> events, int? storeId})> batches = [];

  /// Thrown by the next sends while set.
  Object? failWith;

  @override
  Future<void> send(List<QueuedEvent> events, {int? storeId}) async {
    final failure = failWith;
    if (failure != null) throw failure;
    batches.add((events: List.of(events), storeId: storeId));
  }

  /// Every sent event, oldest first.
  List<QueuedEvent> get sent => [for (final b in batches) ...b.events];
}
